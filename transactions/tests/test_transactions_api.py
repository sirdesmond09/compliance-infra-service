from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from config.constants import DEFAULT_RULES
from core.models import ApiKey, Rule, Transaction
from transactions.services.scoring import ModelResult, ScoringUnavailable
from transactions.tasks import (
    MAX_SCORE_RETRIES,
    requeue_stale_pending_transactions,
    score_transaction,
)

URL = reverse("transactions:transaction-list")
BODY = {
    "amount": "250000.00",
    "currency": "NGN",
    "sender_account": "0123456789",
    "receiver_account": "9876543210",
}


@pytest.fixture
def key_client(user, plans):
    Rule.objects.bulk_create([Rule(user=user, **rule) for rule in DEFAULT_RULES])
    _, raw_key = ApiKey.generate(user=user, plan=plans["growth"])
    client = APIClient()
    client.credentials(HTTP_X_API_KEY=raw_key)
    return client


def model_answers(monkeypatch, decision="approve", score="0.4127"):
    def fake(self, **kwargs):
        return ModelResult(risk_score=Decimal(score), decision=decision, version="v1.3.0")

    monkeypatch.setattr("transactions.services.scoring.ScoringClient.score", fake)


def model_fails(monkeypatch):
    def fake(self, **kwargs):
        raise ScoringUnavailable("timeout")

    monkeypatch.setattr("transactions.services.scoring.ScoringClient.score", fake)


def post(client, body=BODY, key="idem-1"):
    return client.post(URL, body, format="json", HTTP_IDEMPOTENCY_KEY=key)


def test_reply_is_pending_with_rules_decision_and_scoring_is_queued(
    key_client, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks() as callbacks:
        response = post(key_client)

    assert response.status_code == 201
    assert response.data["model_status"] == "pending"
    assert response.data["risk_score"] is None
    assert response.data["final_decision"] == "approve"
    assert len(callbacks) == 1  # score_transaction queued after commit


def test_background_scoring_updates_the_decision(
    key_client, monkeypatch, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks() as callbacks:
        response = post(key_client)

    model_answers(monkeypatch, decision="review", score="0.7")
    callbacks[0]()  # run the background scoring now

    tx = Transaction.objects.get(pk=response.data["id"])
    assert tx.model_status == "scored"
    assert tx.risk_score == Decimal("0.7")
    assert tx.final_decision == "review"


def test_scoring_gives_up_and_marks_failed(key_client, monkeypatch):
    response = post(key_client)
    model_fails(monkeypatch)

    # Run the task as its final attempt (all retries used up).
    score_transaction.apply(args=[response.data["id"]], retries=MAX_SCORE_RETRIES)

    tx = Transaction.objects.get(pk=response.data["id"])
    assert tx.model_status == "failed"
    assert tx.final_decision == "approve"


def test_rule_hit_is_stored_and_escalates_decision(key_client):
    response = post(key_client, {**BODY, "amount": "6000000.00"})

    assert response.data["final_decision"] == "review"
    [hit] = response.data["rule_hits"]
    assert hit["rule_type"] == "amount_above"
    assert hit["amount_threshold"] == "5000000.00"
    assert Transaction.objects.get(pk=response.data["id"]).rule_hits.count() == 1


def test_sweeper_requeues_only_stale_pending(key_client, monkeypatch):
    stale = Transaction.objects.get(pk=post(key_client, key="old").data["id"])
    fresh = Transaction.objects.get(pk=post(key_client, key="new").data["id"])
    Transaction.objects.filter(pk=stale.pk).update(
        created_at=timezone.now() - timedelta(minutes=10)
    )

    queued = []
    monkeypatch.setattr("transactions.tasks.score_transaction.delay", queued.append)
    requeue_stale_pending_transactions()

    assert queued == [stale.pk]
    assert fresh.pk not in queued


def test_same_key_same_body_is_replayed(key_client):
    first = post(key_client)
    second = post(key_client)

    assert second.status_code == 200
    assert second["Idempotent-Replayed"] == "true"
    assert second.data["id"] == first.data["id"]
    assert Transaction.objects.count() == 1


def test_same_key_different_body_is_422(key_client):
    post(key_client)
    response = post(key_client, {**BODY, "amount": "999.00"})
    assert response.status_code == 422


def test_missing_idempotency_key_is_400(key_client):
    response = key_client.post(URL, BODY, format="json")
    assert response.status_code == 400


def test_requires_api_key(api_client):
    assert api_client.post(URL, BODY, format="json").status_code == 401
