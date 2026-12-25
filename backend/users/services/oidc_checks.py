"""What a discovery document says about a provider, before anybody signs in.

Status: ``ok``, ``error`` (login cannot work), ``warning`` (works, but something
recommended is missing) or ``optional`` (only needed for the second factor).
"""

from urllib.parse import urlparse

from users.services.oidc_tokens import ALLOWED_ID_TOKEN_ALGORITHMS, validate_oidc_url

ENDPOINTS = ("authorization_endpoint", "token_endpoint", "jwks_uri")


def _strings(discovery, name):
    value = discovery.get(name)
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _endpoints_on_issuer(discovery, issuer_url):
    host = urlparse(issuer_url).hostname
    try:
        for name in ENDPOINTS:
            validate_oidc_url(str(discovery.get(name) or ""), name, allowed_host=host)
    except ValueError:
        return False
    return True


def provider_checks(discovery: dict, issuer_url: str) -> list[dict]:
    issuer = str(discovery.get("issuer") or "").rstrip("/")
    algorithms = _strings(discovery, "id_token_signing_alg_values_supported")
    levels = _strings(discovery, "acr_values_supported")
    results = [
        ("issuer", issuer == issuer_url.rstrip("/"), "error"),
        ("endpoints", _endpoints_on_issuer(discovery, issuer_url), "error"),
        # Required by the specification; a missing list is no reason to refuse.
        ("signature", not algorithms or bool(set(algorithms) & set(ALLOWED_ID_TOKEN_ALGORITHMS)), "error"),
        ("pkce", "S256" in _strings(discovery, "code_challenge_methods_supported"), "warning"),
        ("logout", discovery.get("backchannel_logout_supported") is True, "warning"),
        ("levels", bool(levels) and discovery.get("claims_parameter_supported") is True, "optional"),
        ("par", bool(discovery.get("pushed_authorization_request_endpoint")), "optional"),
    ]
    return [{"id": name, "status": "ok" if passed else missing} for name, passed, missing in results]
