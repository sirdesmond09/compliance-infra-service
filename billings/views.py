from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from billings.serializers import UsageSerializer
from core.choices import ModelStatus
from core.models import Transaction


class UsageView(APIView):
    """This month's billable usage for the calling API key.

    Billable = transactions the model actually scored (model_status=scored).
    Pending (model not answered yet) and failed (model never answered) are not
    billed; a pending one becomes billable once the background rescore scores
    it. Idempotent replays create no new row and rate-limited (429) calls never
    reach scoring, so neither is counted.
    Uses the default auth: API key + per-plan rate limit.
    """

    @extend_schema(responses=UsageSerializer)
    def get(self, request):
        api_key = request.auth
        now = timezone.now()
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if period_start.month == 12:
            period_end = period_start.replace(year=period_start.year + 1, month=1)
        else:
            period_end = period_start.replace(month=period_start.month + 1)

        count = Transaction.objects.filter(
            api_key=api_key,
            model_status=ModelStatus.SCORED,
            created_at__gte=period_start,
            created_at__lt=period_end,
        ).count()

        return Response(
            UsageSerializer(
                {
                    "key_prefix": api_key.prefix,
                    "plan": api_key.plan.name,
                    "period_start": period_start,
                    "period_end": period_end,
                    "transactions_scored": count,
                }
            ).data
        )
