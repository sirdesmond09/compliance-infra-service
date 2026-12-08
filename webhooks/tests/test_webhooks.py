import hashlib
import hmac
import json
from decimal import Decimal

import pytest
from celery.exceptions import Retry
from django.urls import reverse
from rest_framework.test import APIClient

from config.constants import DEFAULT_RULES, WEBHOOK_MAX_RETRIES
from core.choices import WebhookEventStatus, WebhookEventType
from core.models import ApiKey, Rule, Transaction, WebhookEndpoint, WebhookEvent
from transactions.services.scoring import ModelResult
from webhooks.tasks import send_webhook_event

ENDPOINT_URL = reverse("webhooks:endpoint")
TX_URL = reverse("transactions:transaction-list")
HOOK_URL = "https://partner.example.com/hooks"
BODY = {
    "amount": "75000.00",
    "currency": "NGN",
    "sender_account": "0123456789",
    "receiver_account": "9876543210",
}


class FakeResponse:
    def __init__(self, status_code):
        self.status_code = status_code


@pytest.fixture
def key_client(user, plans, monkeypatch):
    Rule.objects.bulk_create([Rule(user=user, **rule) for rule in DEFAULT_RULES])
    _, raw_key = ApiKey.generate(user=user, plan=plans["growth"])
    client = APIClient()
    client.credentials(HTTP_X_API_KEY=raw_key)

    def model_answers(self, **kwargs):
        return ModelResult(risk_score=Decimal("0.2"), decision="approve", version="v1.3.0")

    monkeypatch.setattr("transactions.services.scoring.ScoringClient.score", model_answers)
    return client


def partner_responds(monkeypatch, status_code):
    """Fake the partner's server. Returns the list of requests it received."""
    received = []

    def fake_post(url, data, headers, timeout):
        received.append({"url": url, "body": data.decode(), "headers": headers})
        return FakeResponse(status_code)

    monkeypatch.setattr("webhooks.tasks.requests.post", fake_post)
    return received


def make_event(user):
    endpoint = WebhookEndpoint.objects.create(
        user=user, url=HOOK_URL, secret=WebhookEndpoint.generate_secret()
    )
    tx = Transaction.objects.create(
        user=user,
        api_key=ApiKey.objects.get(user=user),
        idempotency_key="evt",
        request_hash="x",
        amount=Decimal("1.00"),
        currency="NGN",
        sender_account="1",
        receiver_account="2",
        final_decision="approve",
    )
    return WebhookEvent.objects.create(
        endpoint=endpoint,
        transaction=tx,
        event_type=WebhookEventType.TRANSACTION_SCORED,
        payload='{"event_type":"transaction.scored"}',
    )


def test_secret_is_returned_only_when_endpoint_is_first_set(jwt_client):
    first = jwt_client.put(ENDPOINT_URL, {"url": HOOK_URL}, format="json")
    second = jwt_client.put(ENDPOINT_URL, {"url": HOOK_URL + "/v2"}, format="json")

    assert first.status_code == 201
    assert first.data["secret"].startswith("whsec_")
    assert second.status_code == 200
    assert "secret" not in second.data


def test_scoring_sends_a_signed_webhook(
    jwt_client, key_client, monkeypatch, django_capture_on_commit_callbacks
):
    secret = jwt_client.put(ENDPOINT_URL, {"url": HOOK_URL}, format="json").data["secret"]
    received = partner_responds(monkeypatch, 200)

    with django_capture_on_commit_callbacks(execute=True):
        key_client.post(TX_URL, BODY, format="json", HTTP_IDEMPOTENCY_KEY="k1")

    [webhook] = received
    headers = webhook["headers"]
    expected = hmac.new(
        secret.encode(),
        f"{headers['X-Vantrace-Timestamp']}.{webhook['body']}".encode(),
        hashlib.sha256,
    ).hexdigest()
    assert headers["X-Vantrace-Signature"] == f"sha256={expected}"
    assert headers["X-Vantrace-Event-Type"] == "transaction.scored"
    assert json.loads(webhook["body"])["data"]["final_decision"] == "approve"
    assert WebhookEvent.objects.get().status == WebhookEventStatus.DELIVERED


def test_no_endpoint_means_no_webhook(key_client, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        key_client.post(TX_URL, BODY, format="json", HTTP_IDEMPOTENCY_KEY="k1")
    assert not WebhookEvent.objects.exists()


def test_server_error_is_retried(user, key_client, monkeypatch):
    event = make_event(user)
    partner_responds(monkeypatch, 500)

    with pytest.raises(Retry):
        send_webhook_event.run(event.pk)

    event.refresh_from_db()
    assert event.status == WebhookEventStatus.PENDING
    assert event.attempts == 1
    assert event.last_status_code == 500


def test_client_error_is_not_retried(user, key_client, monkeypatch):
    event = make_event(user)
    partner_responds(monkeypatch, 400)

    send_webhook_event.run(event.pk)

    event.refresh_from_db()
    assert event.status == WebhookEventStatus.FAILED


def test_gives_up_after_max_retries(user, key_client, monkeypatch):
    event = make_event(user)
    partner_responds(monkeypatch, 503)

    send_webhook_event.apply(args=[event.pk], retries=WEBHOOK_MAX_RETRIES)

    event.refresh_from_db()
    assert event.status == WebhookEventStatus.FAILED
