import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Plan

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def plans(db):
    call_command("seed_plans")
    return {plan.name: plan for plan in Plan.objects.all()}


@pytest.fixture
def user(db):
    return User.objects.create_user(
        username="partner", email="partner@example.com", password="S3cure-pass-123"
    )


@pytest.fixture
def jwt_client(user):
    client = APIClient()
    access = RefreshToken.for_user(user).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client
