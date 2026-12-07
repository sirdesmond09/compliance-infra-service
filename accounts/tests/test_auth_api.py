from django.urls import reverse

from core.choices.audit import AuditAction
from core.models import AuditLog

REGISTER_URL = reverse("accounts:register")
LOGIN_URL = reverse("accounts:login")


def test_register_creates_user_and_audits(api_client, db, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(
            REGISTER_URL,
            {"username": "acme", "email": "ops@acme.com", "password": "S3cure-pass-123"},
        )

    assert response.status_code == 201
    assert "password" not in response.data
    assert AuditLog.objects.filter(
        action=AuditAction.REGISTERED, actor__username="acme"
    ).exists()


def test_login_success_returns_tokens_and_audits(
    api_client, user, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(
            LOGIN_URL, {"username": "partner", "password": "S3cure-pass-123"}
        )

    assert response.status_code == 200
    assert {"access", "refresh"} <= response.data.keys()
    assert AuditLog.objects.filter(action=AuditAction.LOGIN_SUCCEEDED, actor=user).exists()


def test_login_failure_is_401_and_audited(
    api_client, user, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        response = api_client.post(LOGIN_URL, {"username": "partner", "password": "wrong"})

    assert response.status_code == 401
    log = AuditLog.objects.get(action=AuditAction.LOGIN_FAILED)
    assert log.actor is None
    assert log.metadata["username"] == "partner"


def test_login_is_throttled_per_ip(api_client, user):
    for _ in range(10):
        api_client.post(LOGIN_URL, {"username": "partner", "password": "wrong"})

    response = api_client.post(LOGIN_URL, {"username": "partner", "password": "wrong"})
    assert response.status_code == 429
