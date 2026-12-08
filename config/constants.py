from decimal import Decimal

from core.choices import Decision, RuleAction, RuleType

# API keys
API_KEY_PREFIX = "vt_"
API_KEY_DISPLAY_PREFIX_LENGTH = 12
API_KEY_HEADER = "X-API-Key"

# Rate limiting
RATE_LIMIT_WINDOW_SECONDS = 60

DEFAULT_PLANS = {
    "starter": 60,
    "growth": 600,
}

# Transactions / scoring model
IDEMPOTENCY_HEADER = "Idempotency-Key"
MODEL_TIMEOUT_SECONDS = 5

# Sweeper: re-queue the rescore for transactions stuck in "pending"
# (e.g. the server restarted before the rescore job was queued).
PENDING_SWEEP_INTERVAL_SECONDS = 60
STALE_PENDING_AFTER_SECONDS = 5 * 60

# Webhooks
WEBHOOK_SECRET_PREFIX = "whsec_"
WEBHOOK_TIMEOUT_SECONDS = 5
WEBHOOK_MAX_RETRIES = 8
WEBHOOK_RETRY_BASE_SECONDS = 10
WEBHOOK_SIGNATURE_HEADER = "X-Vantrace-Signature"
WEBHOOK_TIMESTAMP_HEADER = "X-Vantrace-Timestamp"
WEBHOOK_EVENT_TYPE_HEADER = "X-Vantrace-Event-Type"
WEBHOOK_EVENT_ID_HEADER = "X-Vantrace-Event-Id"

# Rules
DECISION_SEVERITY = {
    Decision.APPROVE: 0,
    Decision.REVIEW: 1,
    Decision.DECLINE: 2,
}

RULE_PARAM_FIELDS = ["amount_threshold", "currency", "max_count", "window_minutes"]

RULE_REQUIRED_FIELDS = {
    RuleType.AMOUNT_ABOVE: ["amount_threshold", "currency"],
    RuleType.SENDER_VELOCITY: ["max_count", "window_minutes"],
    RuleType.BLOCKLISTED_RECEIVER: [],
}

DEFAULT_RULES = [
    {
        "rule_type": RuleType.AMOUNT_ABOVE,
        "action": RuleAction.REVIEW,
        "amount_threshold": Decimal("5000000.00"),
        "currency": "NGN",
    },
    {
        "rule_type": RuleType.SENDER_VELOCITY,
        "action": RuleAction.REVIEW,
        "max_count": 5,
        "window_minutes": 10,
    },
    {
        "rule_type": RuleType.BLOCKLISTED_RECEIVER,
        "action": RuleAction.DECLINE,
    },
]
