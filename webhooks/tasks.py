import time

import requests
from celery import shared_task
from django.utils import timezone

from config.constants import (
    WEBHOOK_EVENT_ID_HEADER,
    WEBHOOK_EVENT_TYPE_HEADER,
    WEBHOOK_MAX_RETRIES,
    WEBHOOK_RETRY_BASE_SECONDS,
    WEBHOOK_SIGNATURE_HEADER,
    WEBHOOK_TIMEOUT_SECONDS,
    WEBHOOK_TIMESTAMP_HEADER,
)
from core.choices import WebhookEventStatus
from core.models import WebhookEvent
from webhooks.services import WebhookService

# Client errors worth retrying: request timeout and rate limited.
RETRYABLE_4XX = {408, 429}


@shared_task(bind=True, max_retries=WEBHOOK_MAX_RETRIES)
def send_webhook_event(self, event_id):
    """POST one webhook event to the partner, signed. Retries on network errors,
    5xx, 408 and 429 with exponential backoff (10 s, 20 s, 40 s ...). Any other
    4xx means the partner rejected it, so we stop."""
    event = WebhookEvent.objects.select_related("endpoint").get(pk=event_id)
    if event.status != WebhookEventStatus.PENDING:
        return

    endpoint = event.endpoint
    timestamp = str(int(time.time()))
    signature = WebhookService.sign(endpoint.secret, timestamp, event.payload)
    headers = {
        "Content-Type": "application/json",
        WEBHOOK_SIGNATURE_HEADER: f"sha256={signature}",
        WEBHOOK_TIMESTAMP_HEADER: timestamp,
        WEBHOOK_EVENT_TYPE_HEADER: event.event_type,
        WEBHOOK_EVENT_ID_HEADER: str(event.pk),
    }

    event.attempts += 1
    retryable = True
    try:
        response = requests.post(
            endpoint.url,
            data=event.payload.encode(),
            headers=headers,
            timeout=WEBHOOK_TIMEOUT_SECONDS,
        )
        event.last_status_code = response.status_code
        if 200 <= response.status_code < 300:
            event.status = WebhookEventStatus.DELIVERED
            event.delivered_at = timezone.now()
            event.last_error = ""
            event.save()
            return
        event.last_error = f"HTTP {response.status_code}"
        retryable = response.status_code >= 500 or response.status_code in RETRYABLE_4XX
    except requests.RequestException as exc:
        event.last_error = str(exc)[:255]

    if retryable and self.request.retries < self.max_retries:
        event.save()
        raise self.retry(countdown=WEBHOOK_RETRY_BASE_SECONDS * 2**self.request.retries)

    event.status = WebhookEventStatus.FAILED
    event.save()
