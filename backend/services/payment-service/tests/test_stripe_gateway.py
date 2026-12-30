import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import pytest
import stripe

from app.services import stripe_gateway

SECRET = "whsec_test_only"
PAYLOAD = json.dumps({
    "id": "evt_1",
    "object": "event",
    "type": "payment_intent.succeeded",
    "data": {"object": {"id": "pi_1", "object": "payment_intent", "amount_received": 5000, "currency": "usd"}},
}).encode()


@pytest.fixture(autouse=True)
def webhook_secret(monkeypatch):
    monkeypatch.setattr(stripe_gateway, "get_settings", lambda: SimpleNamespace(stripe_webhook_secret=SECRET))


def test_signed_event_is_returned_as_plain_dicts():
    timestamp = str(int(time.time()))
    digest = hmac.new(SECRET.encode(), timestamp.encode() + b"." + PAYLOAD, hashlib.sha256).hexdigest()

    event = stripe_gateway.construct_webhook_event(PAYLOAD, f"t={timestamp},v1={digest}")

    # The webhook endpoint reads the payment with .get(), so nested values must be dicts.
    assert event["data"]["object"].get("amount_received") == 5000


def test_bad_signature_is_rejected():
    with pytest.raises(stripe.SignatureVerificationError):
        stripe_gateway.construct_webhook_event(PAYLOAD, f"t={int(time.time())},v1=bad")
