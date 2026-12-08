from datetime import timedelta
from decimal import Decimal
from itertools import count

from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core.choices import ModelStatus
from core.models import ApiKey, Transaction

URL = reverse("billings:usage")
_ids = count()


def make_tx(api_key, model_status=ModelStatus.SCORED, created_at=None):
    tx = Transaction.objects.create(
        user=api_key.user,
        api_key=api_key,
        idempotency_key=f"bill-{next(_ids)}",
        request_hash="x",
        amount=Decimal("100.00"),
        currency="NGN",
        sender_account="1",
        receiver_account="2",
        model_status=model_status,
        final_decision="approve",
    )
    if created_at:
        Transaction.objects.filter(pk=tx.pk).update(created_at=created_at)
    return tx


def test_counts_only_scored_transactions_for_this_key_this_month(user, plans):
    key_a, raw_a = ApiKey.generate(user=user, plan=plans["starter"])
    key_b, _ = ApiKey.generate(user=user, plan=plans["starter"])

    make_tx(key_a)
    make_tx(key_a)
    make_tx(key_a, model_status=ModelStatus.PENDING)
    make_tx(key_a, model_status=ModelStatus.FAILED)
    make_tx(key_a, created_at=timezone.now().replace(day=1) - timedelta(days=1))
    make_tx(key_b)

    client = APIClient()
    client.credentials(HTTP_X_API_KEY=raw_a)
    response = client.get(URL)

    assert response.status_code == 200
    assert response.data["transactions_scored"] == 2
    assert response.data["key_prefix"] == key_a.prefix
    assert response.data["plan"] == "starter"


def test_usage_requires_api_key(api_client):
    assert api_client.get(URL).status_code == 401
