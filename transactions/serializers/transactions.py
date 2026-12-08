from decimal import Decimal

from rest_framework import serializers

from core.models import Transaction, TransactionRuleHit


class TransactionCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=18, decimal_places=2, min_value=Decimal("0.01")
    )
    currency = serializers.CharField(min_length=3, max_length=3)
    sender_account = serializers.CharField(max_length=34)
    receiver_account = serializers.CharField(max_length=34)

    def validate_currency(self, value):
        if not value.isalpha():
            raise serializers.ValidationError("Use a 3-letter ISO currency code.")
        return value.upper()


class TransactionRuleHitSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransactionRuleHit
        fields = [
            "rule_type",
            "action",
            "reason",
            "amount_threshold",
            "currency",
            "max_count",
            "window_minutes",
        ]
        read_only_fields = fields


class TransactionSerializer(serializers.ModelSerializer):
    rule_hits = TransactionRuleHitSerializer(many=True, read_only=True)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "amount",
            "currency",
            "sender_account",
            "receiver_account",
            "final_decision",
            "model_status",
            "risk_score",
            "model_decision",
            "model_version",
            "rule_hits",
            "created_at",
        ]
        read_only_fields = fields
