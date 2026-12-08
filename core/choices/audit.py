from django.db import models


class AuditAction(models.TextChoices):
    REGISTERED = "registered", "Registered"
    LOGIN_SUCCEEDED = "login_succeeded", "Login succeeded"
    LOGIN_FAILED = "login_failed", "Login failed"
    API_KEY_CREATED = "api_key_created", "API key created"
    API_KEY_REVOKED = "api_key_revoked", "API key revoked"
    RULE_UPDATED = "rule_updated", "Rule updated"
    BLOCKLIST_ADDED = "blocklist_added", "Account added to blocklist"
    BLOCKLIST_REMOVED = "blocklist_removed", "Account removed from blocklist"
    WEBHOOK_ENDPOINT_SET = "webhook_endpoint_set", "Webhook endpoint set"
    WEBHOOK_SECRET_ROTATED = "webhook_secret_rotated", "Webhook secret rotated"
