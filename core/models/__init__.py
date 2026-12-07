# Re-export every model so the rest of the code does `from core.models import X`
# and Django discovers them under the `core` app.
from .accounts.models import ApiKey, Plan  # noqa: F401
from .audit.models import AuditLog  # noqa: F401
