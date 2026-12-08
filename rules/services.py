from dataclasses import dataclass
from datetime import timedelta

from django.utils import timezone

from config.constants import DECISION_SEVERITY
from core.choices import Decision, RuleType
from core.models import BlockedAccount, Rule, Transaction


@dataclass
class RuleHit:
    rule: Rule
    reason: str


class RuleEngine:
    """Runs a partner's switched-on rules against one transaction."""

    def __init__(self, transaction):
        self.transaction = transaction
        self.rules = {
            rule.rule_type: rule
            for rule in Rule.objects.filter(user=transaction.user, is_enabled=True)
        }

    def run(self):
        """Return the rules that fired, each with a reason."""
        hits = [self.check_amount(), self.check_velocity(), self.check_blocklist()]
        return [hit for hit in hits if hit]

    def check_amount(self):
        rule = self.rules.get(RuleType.AMOUNT_ABOVE)
        tx = self.transaction
        if rule and tx.currency == rule.currency and tx.amount > rule.amount_threshold:
            return RuleHit(
                rule, f"Amount {tx.amount} {tx.currency} is above {rule.amount_threshold}."
            )
        return None

    def check_velocity(self):
        rule = self.rules.get(RuleType.SENDER_VELOCITY)
        if not rule:
            return None
        tx = self.transaction
        since = timezone.now() - timedelta(minutes=rule.window_minutes)
        # Rules run before the transaction is saved, so count the previous
        # ones and add 1 for this one.
        previous = Transaction.objects.filter(
            user=tx.user, sender_account=tx.sender_account, created_at__gte=since
        ).count()
        count = previous + 1
        if count > rule.max_count:
            return RuleHit(
                rule,
                f"{count} transactions from sender {tx.sender_account} in "
                f"{rule.window_minutes} minutes (limit {rule.max_count}).",
            )
        return None

    def check_blocklist(self):
        rule = self.rules.get(RuleType.BLOCKLISTED_RECEIVER)
        tx = self.transaction
        if rule and BlockedAccount.objects.filter(
            user=tx.user, account_number=tx.receiver_account
        ).exists():
            return RuleHit(rule, f"Receiver {tx.receiver_account} is on the blocklist.")
        return None

    @staticmethod
    def strictest(decisions):
        """Highest-ranked decision wins: decline > review > approve."""
        return max(decisions, key=DECISION_SEVERITY.__getitem__, default=Decision.APPROVE)
