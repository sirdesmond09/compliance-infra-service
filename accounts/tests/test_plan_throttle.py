from types import SimpleNamespace

from accounts.throttles import PlanRateThrottle
from core.models import ApiKey


def make_request(api_key):
    return SimpleNamespace(auth=api_key)


def test_allows_up_to_plan_limit_then_blocks(user, plans):
    plan = plans["starter"]
    plan.requests_per_minute = 3
    plan.save()
    api_key, _ = ApiKey.generate(user=user, plan=plan)
    throttle = PlanRateThrottle()

    results = [throttle.allow_request(make_request(api_key), None) for _ in range(4)]

    assert results == [True, True, True, False]
    assert 0 < throttle.wait() <= 60


def test_each_key_has_its_own_counter(user, plans):
    plan = plans["starter"]
    plan.requests_per_minute = 1
    plan.save()
    key_a, _ = ApiKey.generate(user=user, plan=plan)
    key_b, _ = ApiKey.generate(user=user, plan=plan)
    throttle = PlanRateThrottle()

    assert throttle.allow_request(make_request(key_a), None)
    assert not throttle.allow_request(make_request(key_a), None)
    assert throttle.allow_request(make_request(key_b), None)


def test_fails_open_when_cache_is_down(user, plans, monkeypatch):
    api_key, _ = ApiKey.generate(user=user, plan=plans["starter"])

    def broken(*args, **kwargs):
        raise ConnectionError("redis down")

    monkeypatch.setattr("accounts.throttles.cache.add", broken)

    assert PlanRateThrottle().allow_request(make_request(api_key), None)


def test_ignores_requests_without_api_key():
    assert PlanRateThrottle().allow_request(make_request(None), None)
