from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from config.constants import DEFAULT_RULES
from core.choices import AuditAction
from core.models import Rule
from utils import audit

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=True)
    password = serializers.CharField(write_only=True, validators=[validate_password])

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]
        read_only_fields = ["id"]

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        Rule.objects.bulk_create([Rule(user=user, **rule) for rule in DEFAULT_RULES])
        audit.record(
            AuditAction.REGISTERED,
            request=self.context.get("request"),
            actor=user,
            target=user,
        )
        return user
