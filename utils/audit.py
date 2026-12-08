from functools import partial

from django.db import transaction

from core.models import AuditLog


def get_client_ip(request):
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def record(action, request=None, actor=None, target=None, metadata=None):
    """Write an audit log row once the current DB transaction commits.

    Nothing is logged if the transaction rolls back. Outside an atomic block
    the row is written immediately.
    """
    values = {
        "actor": actor,
        "action": action,
        "target_type": type(target).__name__ if target is not None else "",
        "target_id": str(target.pk) if target is not None else "",
        "metadata": metadata or {},
    }
    if request is not None:
        values["ip_address"] = get_client_ip(request)
        values["user_agent"] = request.META.get("HTTP_USER_AGENT", "")

    # robust=True: a failed audit write must not stop later on-commit callbacks.
    transaction.on_commit(partial(AuditLog.objects.create, **values), robust=True)
