from django.conf import settings
from django.db import models

from core.models.base import TimeStampModel


class Plan(TimeStampModel):
    """A rate-limit tier. Rows (not code) so limits/plans change without a deploy."""

    name = models.CharField(max_length=50, unique=True)
    requests_per_minute = models.PositiveIntegerField()

    def __str__(self):
        return f"{self.name} ({self.requests_per_minute}/min)"


class ApiKey(TimeStampModel):
    """A partner's server credential. The raw key is never stored, only its hash."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_keys"
    )
    # PROTECT: a plan that keys still use cannot be deleted.
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="api_keys")
    # First chars of the raw key, so partners can tell their keys apart.
    prefix = models.CharField(max_length=12)
    # SHA-256 hex of the raw key. unique=True also gives us the lookup index.
    key_hash = models.CharField(max_length=64, unique=True)
    is_active = models.BooleanField(default=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.prefix}… ({self.user}, {self.plan.name})"
