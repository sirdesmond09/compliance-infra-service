import logging
import time

from django.core.cache import cache
from rest_framework.throttling import AnonRateThrottle, BaseThrottle

from config.constants import RATE_LIMIT_WINDOW_SECONDS
from core.models import ApiKey

logger = logging.getLogger(__name__)


class AuthRateThrottle(AnonRateThrottle):
    """Per-IP limit on the open register/login endpoints."""

    scope = "auth"


class PlanRateThrottle(BaseThrottle):
    """Fixed-window limit per API key, using the key's plan.

    One counter per key per minute ("rl:<key id>:<minute>"), incremented
    atomically in Redis so all gunicorn workers share it. Fails open if the
    cache is unavailable.
    """

    def allow_request(self, request, view):
        api_key = request.auth
        if not isinstance(api_key, ApiKey):
            return True

        now = int(time.time())
        self.wait_seconds = RATE_LIMIT_WINDOW_SECONDS - (now % RATE_LIMIT_WINDOW_SECONDS)
        cache_key = f"rl:{api_key.pk}:{now // RATE_LIMIT_WINDOW_SECONDS}"

        try:
            cache.add(cache_key, 0, timeout=RATE_LIMIT_WINDOW_SECONDS)
            count = cache.incr(cache_key)
        except Exception:
            logger.warning("Rate limiter unavailable, failing open", exc_info=True)
            return True

        return count <= api_key.plan.requests_per_minute

    def wait(self):
        return self.wait_seconds
