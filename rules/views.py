from django.db import transaction
from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.choices import AuditAction
from core.models import BlockedAccount, Rule
from rules.serializers import BlockedAccountSerializer, RuleSerializer
from utils import audit


class RuleViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """A partner's rules. Rules are created at registration, so only list,
    retrieve and PATCH are exposed."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = RuleSerializer
    http_method_names = ["get", "patch"]

    def get_queryset(self):
        return Rule.objects.filter(user=self.request.user)


class BlockedAccountViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = BlockedAccountSerializer

    def get_queryset(self):
        return BlockedAccount.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_destroy(self, instance):
        audit.record(
            AuditAction.BLOCKLIST_REMOVED,
            request=self.request,
            actor=self.request.user,
            target=instance,
            metadata={"account_number": instance.account_number},
        )
        instance.delete()
