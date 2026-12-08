from django.urls import include, path

urlpatterns = [
    path("accounts/", include("accounts.urls")),
    path("", include("rules.urls")),
    path("", include("transactions.urls")),
    path("", include("webhooks.urls")),
    path("", include("billings.urls")),
]
