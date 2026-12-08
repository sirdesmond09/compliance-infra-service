from django.db import models


class WebhookEventType(models.TextChoices):
    TRANSACTION_SCORED = "transaction.scored", "Transaction scored"


class WebhookEventStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    DELIVERED = "delivered", "Delivered"
    FAILED = "failed", "Failed"
