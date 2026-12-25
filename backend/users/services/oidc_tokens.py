"""Server-to-server part of OIDC: discovery, signing keys, code exchange, token checks.

Every URL taken from the discovery document must be HTTPS on the issuer's host.
Discovery and keys are cached for a few minutes; an unknown key id reloads the
keys once, so a key rotation at the provider does not lock anybody out.
"""

import hashlib
import logging
import time
from urllib.parse import urlparse, urlunparse

import jwt as pyjwt
import requests
from django.core.cache import cache

logger = logging.getLogger("users.oidc_views")

# Asymmetric signatures only; never trust the algorithm named in the token.
ALLOWED_ID_TOKEN_ALGORITHMS = ("RS256", "RS384", "RS512", "PS256", "PS384", "PS512", "ES256", "ES384", "ES512")
PROVIDER_CACHE_SECONDS = 600
LOGOUT_EVENT = "http://schemas.openid.net/event/backchannel-logout"
# How old (seconds) a logout token may be, in both directions.
LOGOUT_TOKEN_MAX_AGE = 300
# Anybody can post logout tokens; unknown key ids must not flood the provider.
KEY_RELOAD_PAUSE = 10


class OIDCProviderError(Exception):
    """The provider refused or answered in an unusable way."""


def validate_oidc_url(url: str, label: str = "URL", *, allowed_host: str | None = None) -> str:
    """Return ``url`` if it is HTTPS with a host (and on ``allowed_host``), else raise ValueError.

    ``allowed_host`` keeps a manipulated discovery document from redirecting
    secrets or key lookups to another server.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"OIDC {label} muss ein HTTPS-URL sein (erhalten: {parsed.scheme!r}).")
    if not parsed.netloc:
        raise ValueError(f"OIDC {label} hat keinen gültigen Host.")
    if allowed_host is not None and parsed.hostname != allowed_host:
        raise ValueError(
            f"OIDC {label} zeigt auf einen anderen Host ({parsed.hostname!r}) als der"
            f" konfigurierte Issuer ({allowed_host!r}). Anfrage abgelehnt."
        )
    return url


def provider_endpoint(discovery: dict, name: str, label: str, config) -> str:
    return validate_oidc_url(discovery.get(name) or "", label, allowed_host=urlparse(config.issuer_url).hostname)


def _cache_key(kind: str, url: str) -> str:
    return f"oidc_{kind}_{hashlib.sha256(url.encode()).hexdigest()}"


def fetch_discovery_document(issuer_url: str) -> dict:
    """Load {issuer_url}/.well-known/openid-configuration without using the cache."""
    validate_oidc_url(issuer_url, "Issuer-URL")
    parsed = urlparse(issuer_url)
    # Rebuilt from validated parts plus a fixed suffix, never from the raw string.
    discovery_url = urlunparse(
        (parsed.scheme, parsed.netloc, parsed.path.rstrip("/") + "/.well-known/openid-configuration", "", "", "")
    )
    logger.debug("Fetching OIDC discovery document from %s", discovery_url)
    response = requests.get(discovery_url, timeout=10)
    response.raise_for_status()
    return response.json()


def discovery_document(issuer_url: str, *, reload: bool = False) -> dict:
    key = _cache_key("discovery", issuer_url)
    document = None if reload else cache.get(key)
    if document is None:
        document = fetch_discovery_document(issuer_url)
        cache.set(key, document, PROVIDER_CACHE_SECONDS)
    return document


def _load_jwks(discovery: dict, config, *, reload: bool = False) -> dict:
    parsed = urlparse(provider_endpoint(discovery, "jwks_uri", "JWKS-URI", config))
    # Query and fragment are dropped on purpose.
    url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
    key = _cache_key("jwks", url)
    jwks = None if reload else cache.get(key)
    if jwks is None:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        jwks = response.json()
        cache.set(key, jwks, PROVIDER_CACHE_SECONDS)
    return jwks


def _find_key(jwks: dict, kid, alg: str):
    family = "EC" if alg.startswith("ES") else "RSA"
    for key_data in jwks.get("keys", []):
        if kid is not None and key_data.get("kid") != kid:
            continue
        if key_data.get("kty") != family or key_data.get("use", "sig") != "sig":
            continue
        algorithms = pyjwt.algorithms
        return (algorithms.ECAlgorithm if family == "EC" else algorithms.RSAAlgorithm).from_jwk(key_data)
    return None


def _may_reload_keys(config) -> bool:
    return cache.add(_cache_key("jwks_reload", config.issuer_url), 1, KEY_RELOAD_PAUSE)


def _verified_claims(token: str, discovery: dict, config, *, require, leeway=0, public=False) -> dict:
    """Check signature, audience, issuer and lifetime of a token of the provider.

    ``public`` marks tokens that arrive without a login flow of this browser.
    """
    header = pyjwt.get_unverified_header(token)
    kid = header.get("kid")
    alg = header.get("alg")
    if alg not in ALLOWED_ID_TOKEN_ALGORITHMS:
        raise ValueError(f"Nicht zugelassener Signaturalgorithmus {alg!r}.")

    key = _find_key(_load_jwks(discovery, config), kid, alg)
    if key is None and (not public or _may_reload_keys(config)):
        key = _find_key(_load_jwks(discovery, config, reload=True), kid, alg)
    if key is None:
        raise ValueError(f"Kein passender JWK-Schlüssel für kid={kid!r} gefunden.")

    claims = pyjwt.decode(
        token,
        key=key,
        algorithms=[alg],
        audience=config.client_id,
        leeway=leeway,
        options={"require": require},
    )
    # Lenient about a trailing slash only.
    if claims.get("iss", "").rstrip("/") != config.issuer_url.rstrip("/"):
        raise ValueError("Issuer stimmt nicht überein.")
    return claims


def verify_id_token(id_token: str, discovery: dict, config, nonce: str) -> dict:
    """Check signature, issuer, audience, lifetime and nonce; return the claims."""
    claims = _verified_claims(id_token, discovery, config, require=["exp", "iat", "iss", "aud", "sub"])
    if claims.get("nonce") != nonce:
        raise ValueError("Nonce stimmt nicht überein.")
    return claims


def verify_logout_token(token: str, discovery: dict, config) -> dict:
    """Check a logout token (OIDC Back-Channel Logout 1.0, 2.6); return the claims."""
    claims = _verified_claims(
        token, discovery, config, require=["iat", "iss", "aud", "jti", "events"], leeway=60, public=True
    )
    if abs(time.time() - int(claims["iat"])) > LOGOUT_TOKEN_MAX_AGE:
        raise ValueError("Logout-Token ist zu alt.")
    events = claims["events"]
    if not isinstance(events, dict) or not isinstance(events.get(LOGOUT_EVENT), dict):
        raise ValueError("Kein Logout-Ereignis.")
    # Keeps an id_token from being used as a logout token.
    if "nonce" in claims:
        raise ValueError("Logout-Token enthält eine Nonce.")
    if not isinstance(claims["jti"], str) or not claims["jti"]:
        raise ValueError("Logout-Token ohne Kennung.")
    named = [claims[name] for name in ("sid", "sub") if name in claims]
    if not named or not all(isinstance(value, str) and value for value in named):
        raise ValueError("Logout-Token nennt weder Sitzung noch Konto.")
    return claims


def exchange_code(discovery: dict, config, *, code: str, verifier: str, redirect_uri: str) -> str | None:
    """Redeem the authorization code; returns the raw id_token."""
    response = requests.post(
        provider_endpoint(discovery, "token_endpoint", "Token-Endpunkt", config),
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": config.client_id,
            "client_secret": config.client_secret,
            "code_verifier": verifier,
        },
        timeout=15,
        allow_redirects=False,
    )
    response.raise_for_status()
    return response.json().get("id_token")


def push_authorization_request(discovery: dict, config, params: dict) -> str:
    """Pushed Authorization Request (RFC 9126): the browser only sees an opaque reference."""
    response = requests.post(
        provider_endpoint(discovery, "pushed_authorization_request_endpoint", "PAR-Endpunkt", config),
        data={**params, "client_secret": config.client_secret},
        timeout=15,
        allow_redirects=False,
    )
    if response.status_code not in (200, 201):
        raise OIDCProviderError(f"PAR abgelehnt (HTTP {response.status_code}).")
    request_uri = response.json().get("request_uri")
    if not request_uri:
        raise OIDCProviderError("PAR-Antwort ohne request_uri.")
    return request_uri
