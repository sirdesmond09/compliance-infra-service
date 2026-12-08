from rest_framework.routers import SimpleRouter

from transactions.views import TransactionViewSet

app_name = "transactions"

router = SimpleRouter()
router.register("transactions", TransactionViewSet, basename="transaction")

urlpatterns = router.urls
