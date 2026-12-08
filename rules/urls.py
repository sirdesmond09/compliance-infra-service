from rest_framework.routers import SimpleRouter

from rules.views import BlockedAccountViewSet, RuleViewSet

app_name = "rules"

router = SimpleRouter()
router.register("rules", RuleViewSet, basename="rule")
router.register("blocklist", BlockedAccountViewSet, basename="blocked-account")

urlpatterns = router.urls
