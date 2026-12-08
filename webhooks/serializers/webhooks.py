from django.db import transaction
from rest_framework import serializers

from core.choices import AuditAction
from core.models import WebhookEndpoint, WebhookEvent
from utils import audit


class WebhookEndpointSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookEndpoint
        fields = ["url", "is_active", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        endpoint = WebhookEndpoint.objects.create(
            user=request.user, secret=WebhookEndpoint.generate_secret(), **validated_data
        )
        audit.record(
            AuditAction.WEBHOOK_ENDPOINT_SET,
            request=request,
            actor=request.user,
            target=endpoint,
            metadata={"url": endpoint.url},
        )
        return endpoint

    @transaction.atomic
    def update(self, instance, validated_data):
        before = instance.url
        instance = super().update(instance, validated_data)
        audit.record(
            AuditAction.WEBHOOK_ENDPOINT_SET,
            request=self.context["request"],
            actor=instance.user,
            target=instance,
            metadata={"before": before, "url": instance.url, "is_active": instance.is_active},
        )
        return instance


class WebhookEndpointCreatedSerializer(WebhookEndpointSerializer):
    """Returned once, when the endpoint is first set: includes the secret."""

    class Meta(WebhookEndpointSerializer.Meta):
        fields = WebhookEndpointSerializer.Meta.fields + ["secret"]
        read_only_fields = fields


class WebhookSecretSerializer(serializers.Serializer):
    secret = serializers.CharField(read_only=True)


class WebhookEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookEvent
        fields = [
            "id",
            "transaction",
            "event_type",
            "status",
            "attempts",
            "last_status_code",
            "last_error",
            "delivered_at",
            "created_at",
        ]
        read_only_fields = fields
