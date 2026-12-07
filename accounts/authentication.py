from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import authentication, exceptions

from accounts.services import hash_key
from core.models import ApiKey

API_KEY_HEADER = "X-API-Key"


class ApiKeyAuthentication(authentication.BaseAuthentication):
    """Authenticate partner servers with the X-API-Key header.

    On success request.user is the key's owner and request.auth is the ApiKey,
    with its plan already loaded for rate limiting.
    """

    def authenticate(self, request):
        raw_key = request.headers.get(API_KEY_HEADER)
        if not raw_key:
            return None

        try:
            api_key = ApiKey.objects.select_related("plan", "user").get(
                key_hash=hash_key(raw_key)
            )
        except ApiKey.DoesNotExist:
            raise exceptions.AuthenticationFailed("Invalid API key.")

        if not api_key.is_active:
            raise exceptions.AuthenticationFailed("API key has been revoked.")

        return api_key.user, api_key

    def authenticate_header(self, request):
        return API_KEY_HEADER


class ApiKeyAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "accounts.authentication.ApiKeyAuthentication"
    name = "ApiKeyAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": API_KEY_HEADER}
