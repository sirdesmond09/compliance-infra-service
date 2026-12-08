from django.db import transaction
from rest_framework import serializers

from config.constants import RULE_PARAM_FIELDS, RULE_REQUIRED_FIELDS
from core.choices import AuditAction
from core.models import BlockedAccount, Rule
from utils import audit


class RuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rule
        fields = [
            "id",
            "rule_type",
            "is_enabled",
            "action",
            "amount_threshold",
            "currency",
            "max_count",
            "window_minutes",
            "updated_at",
        ]
        read_only_fields = ["id", "rule_type", "updated_at"]

    def validate_currency(self, value):
        if value and (len(value) != 3 or not value.isalpha()):
            raise serializers.ValidationError("Use a 3-letter ISO currency code.")
        return value.upper()

    def validate(self, attrs):
        required = RULE_REQUIRED_FIELDS[self.instance.rule_type]
        errors = {}
        for field in RULE_PARAM_FIELDS:
            value = attrs.get(field, getattr(self.instance, field))
            if field in required and value in (None, ""):
                errors[field] = "Required for this rule type."
            elif field not in required and field in attrs and attrs[field] not in (None, ""):
                errors[field] = "Not used by this rule type."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def _snapshot(self, rule):
        editable = [f for f in self.Meta.fields if f not in self.Meta.read_only_fields]
        return {field: str(getattr(rule, field)) for field in editable}

    @transaction.atomic
    def update(self, instance, validated_data):
        before = self._snapshot(instance)
        instance = super().update(instance, validated_data)
        audit.record(
            AuditAction.RULE_UPDATED,
            request=self.context.get("request"),
            actor=instance.user,
            target=instance,
            metadata={
                "rule_type": instance.rule_type,
                "before": before,
                "after": self._snapshot(instance),
            },
        )
        return instance


class BlockedAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockedAccount
        fields = ["id", "account_number", "reason", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_account_number(self, value):
        user = self.context["request"].user
        if BlockedAccount.objects.filter(user=user, account_number=value).exists():
            raise serializers.ValidationError("Account is already on the blocklist.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        blocked = BlockedAccount.objects.create(user=request.user, **validated_data)
        audit.record(
            AuditAction.BLOCKLIST_ADDED,
            request=request,
            actor=request.user,
            target=blocked,
            metadata={"account_number": blocked.account_number, "reason": blocked.reason},
        )
        return blocked
