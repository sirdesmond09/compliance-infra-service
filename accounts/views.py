from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.views import TokenObtainPairView

from accounts import services
from accounts.serializers import (
    ApiKeyCreatedSerializer,
    ApiKeyCreateSerializer,
    ApiKeySerializer,
    RegisterSerializer,
)
from accounts.throttles import AuthRateThrottle
from core.choices.audit import AuditAction
from core.models import ApiKey
from utils import audit


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthRateThrottle]

    def perform_create(self, serializer):
        user = serializer.save()
        audit.record(
            AuditAction.REGISTERED, request=self.request, actor=user, target=user
        )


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
    serializer_class = ApiKeySerializer

    def get_queryset(self):
        return ApiKey.objects.filter(user=self.request.user).select_related("plan")

    @extend_schema(request=ApiKeyCreateSerializer, responses=ApiKeyCreatedSerializer)
    def create(self, request, *args, **kwargs):
        serializer = ApiKeyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        api_key, raw_key = services.create_api_key(
            user=request.user, plan=serializer.validated_data["plan"], request=request
        )
        api_key.key = raw_key
        return Response(
            ApiKeyCreatedSerializer(api_key).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(request=None, responses={204: None})
    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        # get_object() is scoped by get_queryset, so another user's key is a 404.
        services.revoke_api_key(self.get_object(), request=request)
        return Response(status=status.HTTP_204_NO_CONTENT)
