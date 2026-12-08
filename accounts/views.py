from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts.serializers import (
    ApiKeyCreateSerializer,
    ApiKeySerializer,
    RegisterSerializer,
)
from accounts.throttles import AuthRateThrottle
from core.choices import AuditAction
from core.models import ApiKey
from utils import audit


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]


class LoginView(TokenObtainPairView):
    """SimpleJWT login (username + password), with audit logging."""

    throttle_classes = [AuthRateThrottle]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except AuthenticationFailed:
            audit.record(
                AuditAction.LOGIN_FAILED,
                request=request,
                metadata={"username": request.data.get("username", "")},
            )
            raise

        audit.record(
            AuditAction.LOGIN_SUCCEEDED, request=request, actor=serializer.user
        )
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class ApiKeyViewSet(
    mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    """Key management for logged-in partners. JWT only: an API key cannot be
    used to create or revoke keys."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ApiKey.objects.filter(user=self.request.user).select_related("plan")

    def get_serializer_class(self):
        if self.action == "create":
            return ApiKeyCreateSerializer
        return ApiKeySerializer

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def revoke(self, request, pk=None):
        # get_object() is scoped by get_queryset, so another user's key is a 404.
        api_key = self.get_object()
        if api_key.is_active:
            api_key.revoke()
            audit.record(
                AuditAction.API_KEY_REVOKED,
                request=request,
                actor=request.user,
                target=api_key,
                metadata={"prefix": api_key.prefix},
            )
        return Response(status=status.HTTP_204_NO_CONTENT)
