from django.contrib import admin

from core.models import Transaction, TransactionRuleHit


class TransactionRuleHitInline(admin.TabularInline):
    model = TransactionRuleHit
    extra = 0
    can_delete = False
    readonly_fields = [
        "rule_type",
        "action",
        "reason",
        "amount_threshold",
        "currency",
        "max_count",
        "window_minutes",
    ]
    fields = readonly_fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    """Read-only: transactions are financial and billing records."""

    list_display = [
        "id",
        "user",
        "amount",
        "currency",
        "final_decision",
        "model_status",
        "risk_score",
        "created_at",
    ]
    list_filter = ["final_decision", "model_status", "currency"]
    search_fields = ["sender_account", "receiver_account", "idempotency_key", "user__username"]
    inlines = [TransactionRuleHitInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
