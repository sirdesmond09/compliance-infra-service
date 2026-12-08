from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone

from config.constants import MODEL_TIMEOUT_SECONDS, STALE_PENDING_AFTER_SECONDS
from core.choices import ModelStatus, WebhookEventType
from core.models import Transaction
from rules.services import RuleEngine
from transactions.services.scoring import ScoringClient, ScoringUnavailable
from webhooks.services import WebhookService

MAX_SCORE_RETRIES = 5


@shared_task(bind=True, max_retries=MAX_SCORE_RETRIES)
def score_transaction(self, transaction_id):
    """Ask the model to score a pending transaction, update its decision and
    send the transaction.scored webhook.

    Retries with exponential backoff (1, 2, 4, 8, 16 s). After the last retry the
    transaction is marked failed and keeps its rules-only decision.
    """
    tx = Transaction.objects.get(pk=transaction_id)
    if tx.model_status != ModelStatus.PENDING:
        return

    try:
        result = ScoringClient().score(
            amount=tx.amount,
            currency=tx.currency,
            sender_account=tx.sender_account,
            receiver_account=tx.receiver_account,
            timeout=MODEL_TIMEOUT_SECONDS,
        )
    except ScoringUnavailable as exc:
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=2**self.request.retries)
        tx.model_status = ModelStatus.FAILED
        tx.save(update_fields=["model_status", "updated_at"])
        return

    with transaction.atomic():
        # Lock the row so two runs of this task can't both write a score.
        tx = Transaction.objects.select_for_update().get(pk=transaction_id)
        if tx.model_status != ModelStatus.PENDING:
            return
        tx.model_status = ModelStatus.SCORED
        tx.risk_score = result.risk_score
        tx.model_decision = result.decision
        tx.model_version = result.version
        # While pending, final_decision is the strictest of the rules, so
        # combining it with the model gives strictest(rules + model).
        tx.final_decision = RuleEngine.strictest([tx.final_decision, result.decision])
        tx.save()
        WebhookService.queue(tx, WebhookEventType.TRANSACTION_SCORED)


@shared_task
def requeue_stale_pending_transactions():
    """Scheduled sweeper: re-queue scoring for transactions stuck in pending.

    Covers a restart between saving a transaction and queueing its scoring, or
    queued jobs lost from Redis. Duplicates are harmless: score_transaction
    checks the status under a row lock.
    """
    cutoff = timezone.now() - timedelta(seconds=STALE_PENDING_AFTER_SECONDS)
    stale_ids = Transaction.objects.filter(
        model_status=ModelStatus.PENDING, created_at__lt=cutoff
    ).values_list("pk", flat=True)[:500]
    for transaction_id in stale_ids:
        score_transaction.delay(transaction_id)
    return len(stale_ids)
