from django.urls import path

from billings.views import UsageView

app_name = "billings"

urlpatterns = [
    path("billings/usage/", UsageView.as_view(), name="usage"),
]
