import hashlib
import json
from functools import partial

from django.db import IntegrityError, connection, transaction
from rest_framework.exceptions import APIException

from core.models import Transaction, TransactionRuleHit
from rules.services import RuleEngine
from transactions.tasks import score_transaction


class IdempotencyKeyReused(APIException):
    status_code = 422
    default_detail = "Idempotency-Key was already used with a different request body."
    default_code = "idempotency_key_reused"


class TransactionService:
    """Accepts a transaction: runs the rules, saves it as pending and replies.

    The model is never called inside the request. score_transaction asks the
    model in the background, updates the decision and sends the webhook.
    """

    def __init__(self, api_key):
        self.api_key = api_key
        self.user = api_key.user

    def score(self, data, idempotency_key):
        """Return (transaction, created). created is False for an idempotent replay."""
        request_hash = self.hash_request(data)

        existing = Transaction.objects.filter(
            user=self.user, idempotency_key=idempotency_key
        ).first()
        if existing:
            return self._replay(existing, request_hash), False

        try:
            tx = self._create(data, idempotency_key, request_hash)
        except IntegrityError:
            # Two requests with the same key at the same moment: the unique
            # constraint let only one in. Return that one.
            existing = Transaction.objects.get(user=self.user, idempotency_key=idempotency_key)
            return self._replay(existing, request_hash), False
        return tx, True

    @staticmethod
    def hash_request(data):
        canonical = json.dumps(
            {
                "amount": str(data["amount"]),
                "currency": data["currency"],
                "sender_account": data["sender_account"],
                "receiver_account": data["receiver_account"],
            },
            sort_keys=True,
        )
        return hashlib.sha256(canonical.encode()).hexdigest()

    @staticmethod
    def _replay(existing, request_hash):
        if existing.request_hash != request_hash:
            raise IdempotencyKeyReused()
        return existing

    def _lock_sender(self, sender_account):
        """Serialize transactions from the same sender (for this partner) until commit.

        Without it, two requests arriving together could both count the same
        previous transactions and both pass the velocity rule. The advisory lock
        is released automatically when the DB transaction commits or rolls back,
        and other senders are never blocked.
        """
        if connection.vendor != "postgresql":
            return  # tests use SQLite, which has no advisory locks
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s, hashtext(%s))",
                [self.user.pk, sender_account],
            )

    @transaction.atomic
    def _create(self, data, idempotency_key, request_hash):
        self._lock_sender(data["sender_account"])

        tx = Transaction(
            user=self.user,
            api_key=self.api_key,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            **data,
        )

        hits = RuleEngine(tx).run()
        tx.final_decision = RuleEngine.strictest([hit.rule.action for hit in hits])
        tx.save()

        # Saved in the same DB transaction as the payment: both or neither.
        TransactionRuleHit.objects.bulk_create(
            [
                TransactionRuleHit(
                    transaction=tx,
                    rule=hit.rule,
                    rule_type=hit.rule.rule_type,
                    action=hit.rule.action,
                    reason=hit.reason,
                    amount_threshold=hit.rule.amount_threshold,
                    currency=hit.rule.currency,
                    max_count=hit.rule.max_count,
                    window_minutes=hit.rule.window_minutes,
                )
                for hit in hits
            ]
        )

        transaction.on_commit(partial(score_transaction.delay, tx.pk))
        return tx
