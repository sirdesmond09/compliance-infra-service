import hashlib
import hmac
import json
from functools import partial

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction

from core.models import WebhookEndpoint, WebhookEvent
from transactions.serializers import TransactionSerializer


class WebhookService:
    """Builds, records, signs and queues webhook events to a partner's URL."""

    @staticmethod
    def sign(secret, timestamp, body):
        """HMAC-SHA256 of "<timestamp>.<body>" with the partner's secret.

        Including the timestamp lets the partner reject old, replayed webhooks.
        """
        message = f"{timestamp}.{body}".encode()
        return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()

    @staticmethod
    def queue(tx, event_type):
        """Record a webhook event for this transaction and send it after the DB commit.

        Call inside the same DB transaction as the change it reports, so the
        event row exists if and only if the change was saved.
        """
        # Imported here: webhooks.tasks imports this module to sign, so a
        # top-level import would be circular.
        from webhooks.tasks import send_webhook_event

        endpoint = WebhookEndpoint.objects.filter(user_id=tx.user_id, is_active=True).first()
        if endpoint is None:
            return None

        payload = json.dumps(
            {"event_type": event_type, "data": TransactionSerializer(tx).data},
            cls=DjangoJSONEncoder,
            separators=(",", ":"),
        )
        event = WebhookEvent.objects.create(
            endpoint=endpoint, transaction=tx, event_type=event_type, payload=payload
        )
        transaction.on_commit(partial(send_webhook_event.delay, event.pk))
        return event
