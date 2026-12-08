from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from core.choices import AuditAction
from core.models import WebhookEndpoint, WebhookEvent
from utils import audit
from webhooks.serializers import (
    WebhookEndpointCreatedSerializer,
    WebhookEndpointSerializer,
    WebhookEventSerializer,
    WebhookSecretSerializer,
)


class WebhookEndpointView(APIView):
    """The partner's webhook URL. PUT sets it; the secret is returned only the
    first time."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=WebhookEndpointSerializer)
    def get(self, request):
        endpoint = get_object_or_404(WebhookEndpoint, user=request.user)
        return Response(WebhookEndpointSerializer(endpoint).data)

    @extend_schema(
        request=WebhookEndpointSerializer,
        responses={201: WebhookEndpointCreatedSerializer, 200: WebhookEndpointSerializer},
    )
    def put(self, request):
        endpoint = WebhookEndpoint.objects.filter(user=request.user).first()
        serializer = WebhookEndpointSerializer(
            endpoint, data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        endpoint_saved = serializer.save()

        if endpoint is None:
            return Response(
                WebhookEndpointCreatedSerializer(endpoint_saved).data,
                status=status.HTTP_201_CREATED,
            )
        return Response(WebhookEndpointSerializer(endpoint_saved).data)


class RotateWebhookSecretView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=WebhookSecretSerializer)
    @transaction.atomic
    def post(self, request):
        endpoint = get_object_or_404(WebhookEndpoint, user=request.user)
        endpoint.secret = WebhookEndpoint.generate_secret()
        endpoint.save(update_fields=["secret", "updated_at"])
        audit.record(
            AuditAction.WEBHOOK_SECRET_ROTATED,
            request=request,
            actor=request.user,
            target=endpoint,
        )
        return Response(WebhookSecretSerializer({"secret": endpoint.secret}).data)


class WebhookEventListView(generics.ListAPIView):
    """The webhook events we sent to this partner, newest first."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    serializer_class = WebhookEventSerializer

    def get_queryset(self):
        return WebhookEvent.objects.filter(endpoint__user=self.request.user)
