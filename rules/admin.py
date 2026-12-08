from django.contrib import admin

from core.models import BlockedAccount, Rule


@admin.register(Rule)
class RuleAdmin(admin.ModelAdmin):
    list_display = ["user", "rule_type", "is_enabled", "action", "updated_at"]
    list_filter = ["rule_type", "is_enabled", "action"]
    search_fields = ["user__username"]
    readonly_fields = ["user", "rule_type", "created_at", "updated_at"]


@admin.register(BlockedAccount)
class BlockedAccountAdmin(admin.ModelAdmin):
    list_display = ["account_number", "user", "reason", "created_at"]
    search_fields = ["account_number", "user__username"]
