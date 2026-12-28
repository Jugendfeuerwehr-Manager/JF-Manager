"""One authorization request and its one-time state in the browser session."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import urlencode

from django.core.cache import cache

from users.services import oidc_tokens
from users.services.assurance import FRESH_MAX_AGE, Requirement

# How long (seconds) a started login may take at the provider.
STATE_TIMEOUT = 300
FLOW_KEY = "_oidc_flow"
# Trial logins of the setup assistant never share a key with real logins.
TRIAL_FLOW_KEY = "_oidc_trial_flow"
CALLBACK_PATH = "/api/v1/auth/oidc/callback/"


def _pkce_challenge(verifier):
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def _requirement_params(config, requirement: Requirement) -> dict:
    params = {}
    if requirement.second_factor and config.effective_mfa_mode == config.MFAMode.PROVIDER_ACR:
        params["claims"] = json.dumps({"id_token": {"acr": {"essential": True, "values": [config.step_up_acr]}}})
    # Without levels a new authentication is the only way to ask for the factor.
    elif requirement.second_factor:
        params["max_age"] = str(FRESH_MAX_AGE)
    if requirement.fresh:
        params["max_age"] = str(FRESH_MAX_AGE)
    return params


def start(
    request, config, *, next_path, requirement=None, escalated=False, confirm_user=None, popup=False, trial=None
) -> str:
    """Store a new flow in the session and return the authorization URL.

    ``request`` is the Django request. ``escalated`` marks the single automatic
    retry of a login; ``confirm_user`` binds the flow to the signed-in account and
    ``popup`` lets such a confirmation end on the page that closes its window.
    ``trial`` holds the data of a trial login; it cannot sign anybody in.
    Requirements travel server-to-server (PAR) if the provider supports it, so
    they cannot be removed from the URL in the browser.
    """
    discovery = oidc_tokens.discovery_document(config.issuer_url)
    endpoint = oidc_tokens.provider_endpoint(discovery, "authorization_endpoint", "Authorization-Endpunkt", config)
    extra = _requirement_params(config, requirement or Requirement())
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    flow = {
        "state": state,
        "nonce": nonce,
        "verifier": verifier,
        "next": next_path,
        "started_at": int(time.time()),
        "fresh": "max_age" in extra,
        "escalated": escalated,
        "confirm_user": confirm_user.pk if confirm_user else None,
        "popup": popup,
        "trial": trial,
    }
    params = {
        "response_type": "code",
        "client_id": config.client_id,
        "redirect_uri": request.build_absolute_uri(CALLBACK_PATH),
        "scope": config.scope,
        "state": state,
        "nonce": nonce,
        "code_challenge": _pkce_challenge(verifier),
        "code_challenge_method": "S256",
        **extra,
    }
    use_par = extra and discovery.get("pushed_authorization_request_endpoint")
    if use_par or discovery.get("require_pushed_authorization_requests") is True:
        request_uri = oidc_tokens.push_authorization_request(discovery, config, params)
        params = {"client_id": config.client_id, "request_uri": request_uri}
    request.session[TRIAL_FLOW_KEY if trial else FLOW_KEY] = flow
    separator = "&" if "?" in endpoint else "?"
    return endpoint + separator + urlencode(params)


def confirmation_deadline(session_data) -> int | None:
    """Until when a confirmation or trial login of this session can still succeed."""
    flows = [session_data.get(key) or {} for key in (FLOW_KEY, TRIAL_FLOW_KEY)]
    return max(
        (flow["started_at"] + STATE_TIMEOUT for flow in flows if flow.get("confirm_user") or flow.get("trial")),
        default=None,
    )


def _matches(flow, state) -> bool:
    return bool(flow and state) and hmac.compare_digest(str(flow.get("state", "")).encode(), state.encode())


def is_trial(session, state) -> bool:
    return _matches(session.get(TRIAL_FLOW_KEY), state)


def consume(session, state, *, key=FLOW_KEY) -> dict | None:
    """Return the flow for ``state`` once; None if unknown, foreign, expired or reused."""
    flow = session.pop(key, None)
    if not _matches(flow, state):
        return None
    if time.time() - flow.get("started_at", 0) > STATE_TIMEOUT:
        return None
    # Even if two callbacks race with the same session.
    if not cache.add(f"oidc_state_used_{hashlib.sha256(state.encode()).hexdigest()}", 1, STATE_TIMEOUT):
        return None
    return flow
