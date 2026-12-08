from django.db import transaction
from rest_framework import serializers

from core.choices import AuditAction
from core.models import ApiKey, Plan
from utils import audit


class ApiKeySerializer(serializers.ModelSerializer):
    plan = serializers.SlugRelatedField(slug_field="name", queryset=Plan.objects.all())

    class Meta:
        model = ApiKey
        fields = ["id", "prefix", "plan", "is_active", "created_at", "revoked_at"]
        read_only_fields = ["id", "prefix", "is_active", "created_at", "revoked_at"]


class ApiKeyCreateSerializer(ApiKeySerializer):
    """Creates a key. The raw key is in the response once and never again."""

    key = serializers.CharField(read_only=True)

    class Meta(ApiKeySerializer.Meta):
        fields = ApiKeySerializer.Meta.fields + ["key"]

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        api_key, raw_key = ApiKey.generate(user=request.user, plan=validated_data["plan"])
        audit.record(
            AuditAction.API_KEY_CREATED,
            request=request,
            actor=request.user,
            target=api_key,
            metadata={"plan": api_key.plan.name, "prefix": api_key.prefix},
        )
        api_key.key = raw_key
        return api_key
