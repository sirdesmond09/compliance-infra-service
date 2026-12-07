import hashlib
import secrets

from django.db import transaction
from django.utils import timezone

from core.choices.audit import AuditAction
from core.models import ApiKey
from utils import audit

KEY_PREFIX = "vt_"
PREFIX_LENGTH = 12


def hash_key(raw_key):
    # SHA-256, not bcrypt: the key is long and random, so a slow hash adds no
    # security but would add latency to every authenticated request.
    return hashlib.sha256(raw_key.encode()).hexdigest()


def generate_api_key():
    """Return (raw_key, prefix, key_hash)."""
    raw_key = KEY_PREFIX + secrets.token_urlsafe(32)
    return raw_key, raw_key[:PREFIX_LENGTH], hash_key(raw_key)


@transaction.atomic
def create_api_key(user, plan, request=None):
    """Create a key and return (api_key, raw_key). The raw key is not stored."""
    raw_key, prefix, key_hash = generate_api_key()
    api_key = ApiKey.objects.create(
        user=user, plan=plan, prefix=prefix, key_hash=key_hash
    )
    audit.record(
        AuditAction.API_KEY_CREATED,
        request=request,
        actor=user,
        target=api_key,
        metadata={"plan": plan.name, "prefix": prefix},
    )
    return api_key, raw_key


@transaction.atomic
def revoke_api_key(api_key, request=None):
    if not api_key.is_active:
        return api_key

    api_key.is_active = False
    api_key.revoked_at = timezone.now()
    api_key.save(update_fields=["is_active", "revoked_at", "updated_at"])
    audit.record(
        AuditAction.API_KEY_REVOKED,
        request=request,
        actor=api_key.user,
        target=api_key,
        metadata={"prefix": api_key.prefix},
    )
    return api_key
