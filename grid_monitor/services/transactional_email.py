"""Optional HTTPS mail transport; account tokens and queuing remain in accounts.py."""
import hashlib
import json

from flask import current_app
import requests


RESEND_ENDPOINT = "https://api.resend.com/emails"


class EmailDeliveryError(Exception):
    pass


def send_resend_email(message):
    payload = {"from": str(message["From"]), "to": [str(message["To"])],
               "subject": str(message["Subject"]), "text": message.get_content()}
    key = current_app.config.get("AUTH_RESEND_API_KEY", "")
    if not key or not isinstance(key, str) or any(char.isspace() for char in key):
        raise EmailDeliveryError("email_delivery_unconfigured")
    identity = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    try:
        with requests.Session() as session:
            session.trust_env = False
            with session.post(RESEND_ENDPOINT, json=payload,
                    headers={"Authorization": "Bearer " + key, "Accept": "application/json",
                             "Idempotency-Key": "account-mail-" + identity},
                    timeout=(3, 8), allow_redirects=False, stream=True) as response:
                if response.status_code != 200:
                    raise EmailDeliveryError("email_delivery_failed")
                raw = bytearray()
                for chunk in response.iter_content(8192):
                    raw.extend(chunk)
                    if len(raw) > 65536:
                        raise EmailDeliveryError("email_response_invalid")
                result = json.loads(raw)
                if (not isinstance(result, dict) or not isinstance(result.get("id"), str)
                        or not 1 <= len(result["id"]) <= 128):
                    raise EmailDeliveryError("email_response_invalid")
    except (requests.RequestException, ValueError, UnicodeDecodeError):
        raise EmailDeliveryError("email_delivery_failed") from None
