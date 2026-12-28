"""Authentication throttles shared by session login and password actions."""

from rest_framework.throttling import AnonRateThrottle


class LoginThrottle(AnonRateThrottle):
    scope = "login"
    rate = "10/min"


class PasswordActionThrottle(AnonRateThrottle):
    scope = "password_action"
    rate = "5/min"

    def get_cache_key(self, request, view):
        # Apply the same limit to authenticated password-guessing attempts.
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class RejectedLogoutThrottle(AnonRateThrottle):
    """Limits refused logout tokens only: one logout at the provider may end hundreds of sessions."""

    scope = "oidc_logout"
    rate = "60/min"

    def throttle_success(self):
        return True

    def count(self):
        if self.key is not None:
            super().throttle_success()
