from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from config.constants import RULE_REQUIRED_FIELDS
from core.choices import RuleAction, RuleType
from core.models.base import TimeStampModel


class Rule(TimeStampModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rules"
    )
    rule_type = models.CharField(max_length=50, choices=RuleType.choices)
    is_enabled = models.BooleanField(default=True)
    action = models.CharField(max_length=20, choices=RuleAction.choices)

    amount_threshold = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True
    )
    currency = models.CharField(max_length=3, blank=True)
    max_count = models.PositiveIntegerField(null=True, blank=True)
    window_minutes = models.PositiveIntegerField(null=True, blank=True)

    class Meta(TimeStampModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["user", "rule_type"], name="unique_rule_type_per_user"
            )
        ]

    def clean(self):
        missing = [
            field
            for field in RULE_REQUIRED_FIELDS[self.rule_type]
            if getattr(self, field) in (None, "")
        ]
        if missing:
            raise ValidationError({field: "Required for this rule type." for field in missing})

    def __str__(self):
        return f"{self.user} - {self.rule_type}"


class BlockedAccount(TimeStampModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_accounts"
    )
    account_number = models.CharField(max_length=34)
    reason = models.CharField(max_length=255, blank=True)

    class Meta(TimeStampModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["user", "account_number"], name="unique_blocked_account_per_user"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.account_number}"
