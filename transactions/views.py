from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from config.constants import IDEMPOTENCY_HEADER
from core.models import Transaction
from transactions.serializers import TransactionCreateSerializer, TransactionSerializer
from transactions.services.processing import TransactionService


class TransactionViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Score transactions. Uses the default auth: API key + per-plan rate limit."""

    serializer_class = TransactionSerializer

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user).prefetch_related(
            "rule_hits"
        )

    @extend_schema(
        request=TransactionCreateSerializer,
        responses={201: TransactionSerializer, 200: TransactionSerializer},
        parameters=[
            OpenApiParameter(
                IDEMPOTENCY_HEADER,
                location=OpenApiParameter.HEADER,
                required=True,
                description="Unique per transaction. Retries with the same key and "
                "body return the original result.",
            )
        ],
    )
    def create(self, request):
        idempotency_key = request.headers.get(IDEMPOTENCY_HEADER, "").strip()
        if not idempotency_key or len(idempotency_key) > 255:
            raise ValidationError({IDEMPOTENCY_HEADER: "Required, max 255 characters."})

        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tx, created = TransactionService(request.auth).score(
            serializer.validated_data, idempotency_key
        )

        response = Response(
            TransactionSerializer(tx).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
        if not created:
            response["Idempotent-Replayed"] = "true"
        return response
