from django.conf import settings
from django.db import models

from core.choices import Decision, ModelStatus, RuleAction, RuleType
from core.models.base import TimeStampModel


class Transaction(TimeStampModel):
    # PROTECT: transactions are financial/billing records and must not vanish
    # because a user or key is deleted.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="transactions"
    )
    api_key = models.ForeignKey(
        "core.ApiKey", on_delete=models.PROTECT, related_name="transactions"
    )
    idempotency_key = models.CharField(max_length=255)
    request_hash = models.CharField(max_length=64)

    amount = models.DecimalField(max_digits=18, decimal_places=2)
    currency = models.CharField(max_length=3)
    sender_account = models.CharField(max_length=34)
    receiver_account = models.CharField(max_length=34)

    model_status = models.CharField(
        max_length=20, choices=ModelStatus.choices, default=ModelStatus.PENDING
    )
    risk_score = models.DecimalField(max_digits=5, decimal_places=4, null=True, blank=True)
    model_decision = models.CharField(max_length=20, choices=Decision.choices, blank=True)
    model_version = models.CharField(max_length=50, blank=True)

    final_decision = models.CharField(max_length=20, choices=Decision.choices)

    class Meta(TimeStampModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="unique_idempotency_key_per_user"
            )
        ]
        indexes = [
            models.Index(fields=["user", "sender_account", "created_at"]),
            models.Index(fields=["api_key", "created_at"]),
            models.Index(fields=["model_status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.pk} {self.amount} {self.currency} -> {self.final_decision}"


class TransactionRuleHit(models.Model):
    """A rule that fired for a transaction, with the rule's settings at that time."""

    transaction = models.ForeignKey(
        Transaction, on_delete=models.CASCADE, related_name="rule_hits"
    )
    rule = models.ForeignKey(
        "core.Rule", on_delete=models.SET_NULL, null=True, blank=True, related_name="hits"
    )
    rule_type = models.CharField(max_length=50, choices=RuleType.choices)
    action = models.CharField(max_length=20, choices=RuleAction.choices)
    reason = models.CharField(max_length=255)

    amount_threshold = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True
    )
    currency = models.CharField(max_length=3, blank=True)
    max_count = models.PositiveIntegerField(null=True, blank=True)
    window_minutes = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.transaction_id} {self.rule_type} -> {self.action}"
