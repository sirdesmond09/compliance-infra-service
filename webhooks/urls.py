from django.urls import path

from webhooks.views import (
    RotateWebhookSecretView,
    WebhookEndpointView,
    WebhookEventListView,
)

app_name = "webhooks"

urlpatterns = [
    path("webhooks/endpoint/", WebhookEndpointView.as_view(), name="endpoint"),
    path(
        "webhooks/endpoint/rotate-secret/",
        RotateWebhookSecretView.as_view(),
        name="rotate-secret",
    ),
    path("webhooks/events/", WebhookEventListView.as_view(), name="events"),
]
