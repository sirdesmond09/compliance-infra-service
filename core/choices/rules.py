from django.db import models


class RuleType(models.TextChoices):
    AMOUNT_ABOVE = "amount_above", "Amount above threshold"
    SENDER_VELOCITY = "sender_velocity", "Too many transactions from sender"
    BLOCKLISTED_RECEIVER = "blocklisted_receiver", "Receiver on blocklist"


class Decision(models.TextChoices):
    APPROVE = "approve", "Approve"
    REVIEW = "review", "Review"
    DECLINE = "decline", "Decline"


class RuleAction(models.TextChoices):
    REVIEW = Decision.REVIEW.value, Decision.REVIEW.label
    DECLINE = Decision.DECLINE.value, Decision.DECLINE.label
