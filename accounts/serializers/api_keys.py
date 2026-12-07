from rest_framework import serializers

from core.models import ApiKey, Plan


class ApiKeySerializer(serializers.ModelSerializer):
    plan = serializers.SlugRelatedField(slug_field="name", read_only=True)

    class Meta:
        model = ApiKey
        fields = ["id", "prefix", "plan", "is_active", "created_at", "revoked_at"]
        read_only_fields = fields


class ApiKeyCreateSerializer(serializers.Serializer):
    plan = serializers.SlugRelatedField(slug_field="name", queryset=Plan.objects.all())


class ApiKeyCreatedSerializer(ApiKeySerializer):
    """Returned once, on creation only: includes the raw key."""

    key = serializers.CharField(read_only=True)

    class Meta(ApiKeySerializer.Meta):
        fields = ApiKeySerializer.Meta.fields + ["key"]
        read_only_fields = fields
