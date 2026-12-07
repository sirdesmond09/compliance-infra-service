from django.contrib import admin

from core.models import ApiKey, Plan


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ["name", "requests_per_minute", "created_at"]


@admin.register(ApiKey)
class ApiKeyAdmin(admin.ModelAdmin):
    list_display = ["prefix", "user", "plan", "is_active", "created_at", "revoked_at"]
    list_filter = ["is_active", "plan"]
    search_fields = ["prefix", "user__username"]
    readonly_fields = ["prefix", "key_hash", "created_at", "updated_at", "revoked_at"]
