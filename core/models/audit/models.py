from django.conf import settings
from django.db import models

from core.choices.audit import AuditAction


class AuditLog(models.Model):
    """Internal, append-only record of security/config events. Never updated."""

    # Nullable: a failed login has no authenticated actor.
    # SET_NULL: deleting a user must not erase their audit history.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=50, choices=AuditAction.choices)
    # What was acted on, e.g. ("ApiKey", "42"). Plain fields, not a GenericFK,
    # so the row survives the target being deleted.
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.action} by {self.actor}"
