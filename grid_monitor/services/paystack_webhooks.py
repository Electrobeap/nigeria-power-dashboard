"""Bounded, raw-body verification of Paystack's timestamped signing protocol."""
import hashlib
import hmac
import re
import time


TOLERANCE_SECONDS = 300


def signing_secrets(config):
    return tuple(value for value in (
        config.get("PAYSTACK_WEBHOOK_SECRET", ""),
        config.get("PAYSTACK_WEBHOOK_PREVIOUS_SECRET", ""),
    ) if value)


def validate_webhook_config(config):
    secrets = signing_secrets(config)
    for secret in secrets:
        if (not isinstance(secret, str) or not secret.startswith("whsec_")
                or not 22 <= len(secret) <= 512 or any(char.isspace() for char in secret)):
            raise RuntimeError("Configure a valid Paystack test webhook signing secret.")
    if config.get("PAYSTACK_WEBHOOK_PREVIOUS_SECRET") and not config.get("PAYSTACK_WEBHOOK_SECRET"):
        raise RuntimeError("Webhook rotation requires a current signing secret.")
    if not secrets and not config.get("PAYSTACK_WEBHOOK_ALLOW_LEGACY", False):
        raise RuntimeError("Sandbox webhooks require a dedicated signing secret.")


def verify_signature(raw, header, legacy_header, config, *, now=None):
    if not isinstance(raw, bytes):
        return False
    # Presence, including an empty/malformed value, irrevocably selects the new protocol.
    if header is None:
        key = config.get("PAYSTACK_SECRET_KEY", "")
        if (not config.get("PAYSTACK_WEBHOOK_ALLOW_LEGACY", False)
                or not isinstance(key, str) or not key.startswith("sk_test_")
                or not isinstance(legacy_header, str)
                or not re.fullmatch(r"[a-fA-F0-9]{128}", legacy_header)):
            return False
        expected = hmac.new(key.encode(), raw, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, legacy_header.lower())
    if not isinstance(header, str) or not header or len(header) > 4096:
        return False
    timestamp, signatures = None, []
    parts = header.split(",")
    if len(parts) > 32:
        return False
    for part in parts:
        name, separator, value = part.partition("=")
        if not separator:
            continue
        name, value = name.strip(), value.strip()
        if name == "t":
            if timestamp is not None or not re.fullmatch(r"[0-9]{1,12}", value):
                return False
            timestamp = int(value)
        elif name == "v1":
            kid, colon, digest = value.partition(":")
            if (colon and re.fullmatch(r"whk_[A-Za-z0-9_-]{1,128}", kid)
                    and re.fullmatch(r"[0-9a-f]{128}", digest)):
                signatures.append(digest)
    current = int(time.time()) if now is None else now
    if timestamp is None or abs(current - timestamp) > TOLERANCE_SECONDS or not signatures:
        return False
    message = str(timestamp).encode("ascii") + b"." + raw
    for secret in signing_secrets(config):
        expected = hmac.new(secret.encode("utf-8"), message, hashlib.sha512).hexdigest()
        if any(hmac.compare_digest(expected, received) for received in signatures):
            return True
    return False
