"""Current Paystack signing protocol; all secrets and provider data are synthetic."""
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
import json
from types import SimpleNamespace

from flask import Flask
import pytest
from sqlalchemy.exc import SQLAlchemyError

from grid_monitor.billing_models import BillingEvent, BillingPayment
from grid_monitor.extensions import db
from grid_monitor.services import paystack_webhooks as signatures
from grid_monitor.services.paystack import validate_sandbox_config
from tests.billing_support import BillingConfig, SECRET, WEBHOOK, checkout, drain, is_pro, post, renewal


SIGNING = "whsec_synthetic_current_signing_secret_123456789"
PREVIOUS = "whsec_synthetic_previous_signing_secret_1234567"
NOW = 1800000000
RAW = b'{"event":"charge.success","data":{"domain":"test","reference":"test-ref"}}'


def config(**overrides):
    return {"PAYSTACK_WEBHOOK_SECRET": SIGNING, "PAYSTACK_SECRET_KEY": SECRET,
            "PAYSTACK_WEBHOOK_ALLOW_LEGACY": False, **overrides}


def header(raw=RAW, at=NOW, secret=SIGNING, kid="whk_synthetic"):
    digest = hmac.new(secret.encode(), str(at).encode() + b"." + raw, hashlib.sha512).hexdigest()
    return f"t={at},v1={kid}:{digest}"


@pytest.mark.parametrize("offset,valid", [(-301, False), (-300, True), (0, True), (300, True), (301, False)])
def test_freshness_boundaries(offset, valid):
    assert signatures.verify_signature(RAW, header(at=NOW + offset), None, config(), now=NOW) is valid


@pytest.mark.parametrize("value", [None, "", "garbage", "t=invalid,v1=bad", "t=-1,v1=bad",
                                  "t=1.0,v1=bad", "t=\u0661,v1=bad", "x" * 4097,
                                  "t=" + "9" * 100, header() + ",t=" + str(NOW),
                                  header().replace("whk_", "not-a-key_"), header().upper(),
                                  header() + ",x=y" * 33])
def test_missing_malformed_or_duplicate_fields_fail_closed(value):
    assert not signatures.verify_signature(RAW, value, None, config(), now=NOW)


def test_raw_bytes_and_whole_signing_secret_are_required():
    assert signatures.verify_signature(RAW, header(), None, config(), now=NOW)
    for body in (RAW + b" ", json.dumps(json.loads(RAW), indent=2).encode(), RAW.decode()):
        assert not signatures.verify_signature(body, header(), None, config(), now=NOW)
    for secret in (SIGNING.removeprefix("whsec_"), SECRET, PREVIOUS):
        assert not signatures.verify_signature(RAW, header(secret=secret), None, config(), now=NOW)


def test_rotation_unknown_fields_and_constant_time_comparison(monkeypatch):
    calls = []
    compare = hmac.compare_digest
    monkeypatch.setattr(signatures.hmac, "compare_digest", lambda a, b: calls.append((a, b)) or compare(a, b))
    rotating = header(secret=PREVIOUS) + "," + header().split(",", 1)[1] + ",future=ignored"
    assert signatures.verify_signature(RAW, rotating, None, config(), now=NOW)
    assert signatures.verify_signature(RAW, header(secret=PREVIOUS), None,
        config(PAYSTACK_WEBHOOK_PREVIOUS_SECRET=PREVIOUS), now=NOW)
    assert calls and all(len(a) == len(b) == 128 for a, b in calls)


@pytest.mark.parametrize("bad", ["", "malformed", header(at=NOW - 301), header(secret=PREVIOUS)])
def test_new_signature_never_downgrades_to_valid_legacy(bad):
    legacy = hmac.new(SECRET.encode(), RAW, hashlib.sha512).hexdigest()
    enabled = config(PAYSTACK_WEBHOOK_ALLOW_LEGACY=True)
    assert signatures.verify_signature(RAW, None, legacy, enabled, now=NOW)
    assert not signatures.verify_signature(RAW, bad, legacy, enabled, now=NOW)
    assert not signatures.verify_signature(RAW, None, legacy, config(), now=NOW)
    assert not signatures.verify_signature(RAW, header(), legacy, config(PAYSTACK_WEBHOOK_SECRET=""), now=NOW)


@pytest.mark.parametrize("changes", [
    {"PAYSTACK_WEBHOOK_SECRET": ""}, {"PAYSTACK_WEBHOOK_SECRET": SECRET},
    {"PAYSTACK_WEBHOOK_SECRET": SIGNING + "\n"}, {"PAYSTACK_WEBHOOK_SECRET": "whsec_short"},
    {"PAYSTACK_WEBHOOK_SECRET": "", "PAYSTACK_WEBHOOK_PREVIOUS_SECRET": PREVIOUS},
])
def test_startup_rejects_missing_or_invalid_signing_configuration(changes):
    app = Flask(__name__)
    app.config.from_object(BillingConfig)
    app.config.update(config(**changes))
    with pytest.raises(RuntimeError):
        validate_sandbox_config(app)


@pytest.fixture()
def signed_app(billing_app, monkeypatch):
    billing_app.config.update(config())
    monkeypatch.setattr(signatures, "time", SimpleNamespace(time=lambda: billing_app.extensions["billing_clock"][0].timestamp()))
    return billing_app


def deliver(app, event, *, offset=0, extra=None):
    raw = json.dumps(event, separators=(",", ":")).encode()
    at = int(app.extensions["billing_clock"][0].timestamp()) + offset
    return app.test_client().post(WEBHOOK, data=raw, content_type="application/json",
        headers={"Paystack-Signature": header(raw, at), **(extra or {})})


def charge(ref):
    return {"event": "charge.success", "data": {"domain": "test", "reference": ref}}


def test_current_signature_durable_delivery_cli_reconciliation_and_lifecycle(signed_app):
    app = signed_app
    client, reference = checkout(app)
    assert deliver(app, charge(reference), offset=-301).status_code == 401
    first = deliver(app, charge(reference))
    assert first.status_code == 200 and first.json["queued"]
    assert not is_pro(app)  # Acknowledgement is not payment verification.
    with app.app_context():
        db.session.remove()
        assert BillingEvent.query.filter_by(status="pending").count() == 1
    retry = deliver(app, charge(reference), offset=1)
    assert retry.status_code == 200 and not retry.json["queued"]
    result = app.test_cli_runner().invoke(args=["billing-worker", "--once"])
    assert result.exit_code == 0, result.output
    assert is_pro(app)
    with app.app_context():
        assert BillingPayment.query.count() == 1
    invoice = renewal(app)
    assert deliver(app, {"event": "invoice.update", "data": invoice}).status_code == 200
    drain(app)
    assert is_pro(app)
    assert post(client, "/billing/paystack/cancel").status_code == 303
    drain(app)
    assert is_pro(app)  # Paid-through time remains authoritative after cancellation.
    app.extensions["billing_clock"][0] += timedelta(days=29)
    assert not is_pro(app)
    assert not deliver(app, charge(reference)).json["queued"]
    assert not is_pro(app)


def test_failed_charge_never_grants_and_verified_recovery_can(signed_app):
    app = signed_app
    _, reference = checkout(app)
    tx = app.extensions["billing_fake"].transactions[reference]
    tx["status"] = "failed"
    assert deliver(app, charge(reference)).status_code == 200
    drain(app)
    assert not is_pro(app)
    tx["status"] = "success"
    # Reconciliation recovers the provider's current facts even when delivery is deduplicated.
    assert not deliver(app, charge(reference)).json["queued"]
    app.extensions["billing_clock"][0] += timedelta(minutes=16)
    result = app.test_cli_runner().invoke(args=["billing-worker", "--once"])
    assert result.exit_code == 0, result.output
    assert is_pro(app)


def test_new_protocol_http_downgrade_json_limits_and_secret_redaction(signed_app, caplog):
    app = signed_app
    app.config["PAYSTACK_WEBHOOK_ALLOW_LEGACY"] = True
    client = app.test_client()
    legacy = hmac.new(SECRET.encode(), RAW, hashlib.sha512).hexdigest()
    response = client.post(WEBHOOK, data=RAW, headers={"Paystack-Signature": "",
                                                    "X-Paystack-Signature": legacy})
    assert response.status_code == 401
    now = int(app.extensions["billing_clock"][0].timestamp())
    response = client.post(WEBHOOK, data=b"not-json", headers={"Paystack-Signature": header(b"not-json", now)})
    assert response.status_code == 400
    assert client.post(WEBHOOK, data=b"x" * 65537).status_code == 413
    with app.app_context():
        assert BillingEvent.query.count() == 0
    assert SIGNING not in caplog.text and SECRET not in caplog.text


def test_webhook_is_not_acknowledged_when_durable_enqueue_fails(signed_app, monkeypatch):
    def unavailable(*args):
        raise SQLAlchemyError("synthetic database unavailable")
    monkeypatch.setattr("grid_monitor.services.billing._insert_event", unavailable)
    assert deliver(signed_app, charge("synthetic-reference")).status_code == 503
    with signed_app.app_context():
        assert BillingEvent.query.count() == 0


def test_concurrent_current_signatures_enqueue_once(signed_app):
    _, reference = checkout(signed_app)
    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(lambda i: deliver(signed_app, charge(reference), offset=i), range(4)))
    assert all(response.status_code == 200 for response in responses)
    assert sum(response.json["queued"] for response in responses) == 1
    assert not is_pro(signed_app)
    drain(signed_app)
    assert is_pro(signed_app)
    with signed_app.app_context():
        assert BillingPayment.query.count() == 1
