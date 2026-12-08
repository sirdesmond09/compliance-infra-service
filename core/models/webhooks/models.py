import secrets

from django.conf import settings
from django.db import models

from config.constants import WEBHOOK_SECRET_PREFIX
from core.choices import WebhookEventStatus, WebhookEventType
from core.models.base import TimeStampModel


class WebhookEndpoint(TimeStampModel):
    """The partner's URL that receives webhooks. One per partner."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="webhook_endpoint"
    )
    url = models.URLField(max_length=500)
    # Stored readable (not hashed) because we need it to sign every webhook.
    secret = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.user} -> {self.url}"

    @staticmethod
    def generate_secret():
        return WEBHOOK_SECRET_PREFIX + secrets.token_urlsafe(32)


class WebhookEvent(TimeStampModel):
    """One webhook event to send, and what happened when we tried."""

    endpoint = models.ForeignKey(
        WebhookEndpoint, on_delete=models.CASCADE, related_name="events"
    )
    transaction = models.ForeignKey(
        "core.Transaction", on_delete=models.CASCADE, related_name="webhook_events"
    )
    event_type = models.CharField(max_length=50, choices=WebhookEventType.choices)
    # The exact JSON we send, frozen at creation so every retry sends the same body.
    payload = models.TextField()
    status = models.CharField(
        max_length=20, choices=WebhookEventStatus.choices, default=WebhookEventStatus.PENDING
    )
    attempts = models.PositiveIntegerField(default=0)
    last_status_code = models.PositiveIntegerField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.event_type} #{self.transaction_id} -> {self.status}"
