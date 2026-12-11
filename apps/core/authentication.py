from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class ExpiringTokenAuthentication(TokenAuthentication):
    """API tokens expire after NODAA["TOKEN_TTL_HOURS"]. The default allows a week offline,
    long enough for a field rotation without connectivity; the device then signs in again."""

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        ttl = timedelta(hours=settings.NODAA["TOKEN_TTL_HOURS"])
        if token.created < timezone.now() - ttl:
            token.delete()
            raise AuthenticationFailed("Token expired.")
        return user, token
