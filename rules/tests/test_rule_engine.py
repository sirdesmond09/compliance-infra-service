from decimal import Decimal
from itertools import count

import pytest

from config.constants import DEFAULT_RULES
from core.choices import Decision, RuleType
from core.models import ApiKey, BlockedAccount, Rule, Transaction
from rules.services import RuleEngine

_ids = count()


@pytest.fixture
def api_key(user, plans):
    Rule.objects.bulk_create([Rule(user=user, **rule) for rule in DEFAULT_RULES])
    api_key, _ = ApiKey.generate(user=user, plan=plans["starter"])
    return api_key


def make_tx(api_key, save=False, amount="1000", currency="NGN", receiver="2222222222"):
    """An incoming transaction. Rules run before it is saved, so save=False by default."""
    tx = Transaction(
        user=api_key.user,
        api_key=api_key,
        idempotency_key=f"key-{next(_ids)}",
        request_hash="x",
        amount=Decimal(amount),
        currency=currency,
        sender_account="1111111111",
        receiver_account=receiver,
        final_decision=Decision.APPROVE,
    )
    if save:
        tx.save()
    return tx


def rule_types(hits):
    return {hit.rule.rule_type for hit in hits}


def test_no_rules_fire_for_a_normal_transaction(api_key):
    assert RuleEngine(make_tx(api_key)).run() == []


def test_amount_above_threshold_fires(api_key):
    hits = RuleEngine(make_tx(api_key, amount="5000000.01")).run()
    assert rule_types(hits) == {RuleType.AMOUNT_ABOVE}


def test_amount_rule_ignores_other_currencies(api_key):
    assert RuleEngine(make_tx(api_key, amount="9000000", currency="USD")).run() == []


def test_sender_velocity_fires_on_the_sixth_transaction(api_key):
    for _ in range(5):
        assert RuleEngine(make_tx(api_key)).run() == []
        make_tx(api_key, save=True)

    hits = RuleEngine(make_tx(api_key)).run()
    assert rule_types(hits) == {RuleType.SENDER_VELOCITY}


def test_blocklisted_receiver_fires(api_key):
    BlockedAccount.objects.create(user=api_key.user, account_number="2222222222")
    hits = RuleEngine(make_tx(api_key)).run()
    assert rule_types(hits) == {RuleType.BLOCKLISTED_RECEIVER}


def test_switched_off_rule_is_ignored(api_key):
    Rule.objects.filter(rule_type=RuleType.AMOUNT_ABOVE).update(is_enabled=False)
    assert RuleEngine(make_tx(api_key, amount="9000000")).run() == []


def test_strictest_decision_wins():
    assert RuleEngine.strictest([Decision.APPROVE, Decision.REVIEW]) == Decision.REVIEW
    assert RuleEngine.strictest(["approve", "review", "decline"]) == Decision.DECLINE
    assert RuleEngine.strictest([]) == Decision.APPROVE
