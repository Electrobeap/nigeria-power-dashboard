"""Synthetic HTTPS/SMTP transports; never send mail or use a real credential."""
import hashlib
from urllib.parse import urlsplit

from flask import Flask
import pytest
import requests

from grid_monitor.extensions import db
from grid_monitor.services import accounts
from grid_monitor.services.transactional_email import RESEND_ENDPOINT
from grid_monitor.subscription_models import AccountToken, User
from tests import test_subscription_foundation as foundation

account_app = foundation.account_app
customer = foundation.customer


@pytest.mark.parametrize("backend,credential,valid", [
    ("smtp", "smtp.example.test", True), ("smtp", "", False),
    ("resend", "re_synthetic_test_only", True), ("resend", "", False),
    ("unsupported", "unused", False),
])
def test_email_transport_startup_configuration(backend, credential, valid):
    app = Flask(__name__)
    app.config.from_object(foundation.AccountConfig)
    app.config.update(TESTING=False, SESSION_COOKIE_SECURE=True, AUTH_EMAIL_BACKEND=backend,
                      AUTH_EMAIL_VERIFICATION_REQUIRED=True, AUTH_SMTP_HOST="", AUTH_RESEND_API_KEY="")
    app.config["AUTH_SMTP_HOST" if backend == "smtp" else "AUTH_RESEND_API_KEY"] = credential
    if valid:
        accounts.init_accounts(app)
    else:
        with pytest.raises(RuntimeError):
            accounts.init_accounts(app)


@pytest.fixture()
def https_mail(account_app, monkeypatch):
    account_app.config.pop("AUTH_MAIL_SENDER", None)
    account_app.config.update(AUTH_EMAIL_BACKEND="resend", AUTH_RESEND_API_KEY="re_synthetic_test_only")
    state = {"status": 200, "body": b'{"id":"synthetic-delivery"}', "calls": [], "error": None}

    class Response:
        def __init__(self):
            self.status_code = state["status"]
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def iter_content(self, size):
            yield state["body"]

    class Session:
        trust_env = True
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, url, **kwargs):
            assert self.trust_env is False
            state["calls"].append((url, kwargs))
            if state["error"]:
                raise state["error"]
            return Response()

    monkeypatch.setattr("requests.Session", Session)
    return state


@pytest.mark.parametrize("purpose", ["verify", "reset"])
def test_https_delivery_keeps_one_time_token_security(account_app, customer, https_mail, purpose):
    with account_app.app_context():
        db.session.get(User, customer).email_verified_at = None
        db.session.commit()
    accounts._deliver_email(account_app, "customer@example.com", purpose)
    assert len(https_mail["calls"]) == 1
    url, options = https_mail["calls"][0]
    assert url == RESEND_ENDPOINT and options["allow_redirects"] is False
    assert options["timeout"] == (3, 8) and options["stream"] is True
    assert options["headers"]["Authorization"] == "Bearer re_synthetic_test_only"
    assert options["json"]["to"] == ["customer@example.com"]
    assert options["json"]["from"] == "test@example.com"
    text = options["json"]["text"]
    link = next(line for line in text.splitlines() if line.startswith("https://"))
    parsed = urlsplit(link)
    assert parsed.netloc == urlsplit(account_app.config["APP_BASE_URL"]).netloc
    assert not parsed.query and parsed.fragment.startswith("token=")
    token = parsed.fragment.removeprefix("token=")
    assert "24 hours" in text if purpose == "verify" else "30 minutes" in text
    assert token not in options["headers"]["Idempotency-Key"]
    with account_app.app_context():
        row = AccountToken.query.one()
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert accounts.consume_token(token, purpose, "Another strong synthetic passphrase")
        assert not accounts.consume_token(token, purpose, "Another strong synthetic passphrase")


@pytest.mark.parametrize("status,body", [(302, b"redirect"), (401, b"secret-response"),
    (429, b"limit"), (500, b"failure"), (200, b"not-json"), (200, b"{}"),
    (200, b"[]"), (200, b"x" * 65537), (200, b'\xff')],
    ids=["redirect", "unauthorized", "rate-limit", "server-error", "invalid-json",
         "missing-id", "array", "oversized", "invalid-utf8"])
def test_https_failures_are_bounded_and_never_leak_or_verify(account_app, customer, https_mail, caplog, status, body):
    https_mail.update(status=status, body=body)
    with account_app.app_context():
        db.session.get(User, customer).email_verified_at = None
        db.session.commit()
    accounts._deliver_email(account_app, "customer@example.com", "verify")
    assert len(https_mail["calls"]) == 1  # No automatic resend or transport fallback.
    with account_app.app_context():
        assert db.session.get(User, customer).email_verified_at is None
    assert "account_email_delivery_failed" in caplog.text
    for sensitive in ("secret-response", "customer@example.com", "re_synthetic_test_only", "#token="):
        assert sensitive not in caplog.text


def test_timeout_unknown_user_and_disabled_delivery(account_app, customer, https_mail, caplog):
    https_mail["error"] = requests.Timeout("sensitive-address-and-api-key")
    accounts._deliver_email(account_app, "customer@example.com", "reset")
    assert "sensitive-address-and-api-key" not in caplog.text
    accounts._deliver_email(account_app, "unknown@example.com", "reset")
    assert len(https_mail["calls"]) == 1
    with account_app.app_context():
        account_app.config["AUTH_EMAIL_ENABLED"] = False
        assert not accounts.queue_account_email("customer@example.com", "reset")
    assert len(https_mail["calls"]) == 1


def test_smtp_starttls_transport_remains_compatible(account_app, customer, monkeypatch):
    account_app.config.pop("AUTH_MAIL_SENDER", None)
    account_app.config.update(AUTH_EMAIL_BACKEND="smtp", AUTH_SMTP_HOST="smtp.example.test",
                              AUTH_SMTP_USERNAME="synthetic-user", AUTH_SMTP_PASSWORD="synthetic-password")
    calls = []
    class SMTP:
        def __init__(self, host, port, timeout):
            assert (host, port, timeout) == ("smtp.example.test", 587, 10)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def ehlo(self):
            calls.append("ehlo")
        def starttls(self, context):
            assert context.check_hostname
            calls.append("tls")
        def login(self, username, password):
            calls.append("login")
        def send_message(self, message):
            assert "#token=" in message.get_content()
            calls.append("send")
    monkeypatch.setattr(accounts.smtplib, "SMTP", SMTP)
    monkeypatch.setattr(accounts, "send_resend_email", lambda message: pytest.fail("Unexpected HTTPS fallback"))
    accounts._deliver_email(account_app, "customer@example.com", "reset")
    assert calls == ["ehlo", "tls", "ehlo", "login", "send"]
