import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory

from accounts import services
from accounts.authentication import ApiKeyAuthentication
from core.models import ApiKey

KEYS_URL = reverse("accounts:api-key-list")


def revoke_url(pk):
    return reverse("accounts:api-key-revoke", args=[pk])


def test_create_returns_raw_key_once_and_stores_only_hash(jwt_client, plans):
    response = jwt_client.post(KEYS_URL, {"plan": "growth"})

    assert response.status_code == 201
    raw_key = response.data["key"]
    api_key = ApiKey.objects.get(pk=response.data["id"])
    assert api_key.key_hash == services.hash_key(raw_key)
    assert raw_key not in api_key.key_hash
    assert api_key.plan.name == "growth"

    listed = jwt_client.get(KEYS_URL).data[0]
    assert "key" not in listed and "key_hash" not in listed


def test_create_requires_valid_plan(jwt_client, plans):
    assert jwt_client.post(KEYS_URL, {}).status_code == 400
    assert jwt_client.post(KEYS_URL, {"plan": "gold"}).status_code == 400


def test_revoke_returns_204_and_key_stops_working(jwt_client, user, plans):
    api_key, raw_key = services.create_api_key(user=user, plan=plans["starter"])

    response = jwt_client.post(revoke_url(api_key.pk))

    assert response.status_code == 204
    request = APIRequestFactory().get("/", HTTP_X_API_KEY=raw_key)
    with pytest.raises(AuthenticationFailed, match="revoked"):
        ApiKeyAuthentication().authenticate(request)


def test_cannot_revoke_another_users_key(jwt_client, plans):
    other = get_user_model().objects.create_user(username="other", password="x")
    api_key, _ = services.create_api_key(user=other, plan=plans["starter"])

    assert jwt_client.post(revoke_url(api_key.pk)).status_code == 404


def test_api_key_cannot_manage_keys(api_client, user, plans):
    _, raw_key = services.create_api_key(user=user, plan=plans["starter"])
    api_client.credentials(HTTP_X_API_KEY=raw_key)

    assert api_client.get(KEYS_URL).status_code == 401
