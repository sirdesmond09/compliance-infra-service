import hashlib
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

from config.constants import API_KEY_DISPLAY_PREFIX_LENGTH, API_KEY_PREFIX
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

    @staticmethod
    def hash_key(raw_key):
        # SHA-256, not bcrypt: the key is long and random, so a slow hash adds no
        # security but would add latency to every authenticated request.
        return hashlib.sha256(raw_key.encode()).hexdigest()

    @classmethod
    def generate(cls, user, plan):
        """Create a key and return (api_key, raw_key). The raw key is not stored."""
        raw_key = API_KEY_PREFIX + secrets.token_urlsafe(32)
        api_key = cls.objects.create(
            user=user,
            plan=plan,
            prefix=raw_key[:API_KEY_DISPLAY_PREFIX_LENGTH],
            key_hash=cls.hash_key(raw_key),
        )
        return api_key, raw_key

    def revoke(self):
        if not self.is_active:
            return
        self.is_active = False
        self.revoked_at = timezone.now()
        self.save(update_fields=["is_active", "revoked_at", "updated_at"])
