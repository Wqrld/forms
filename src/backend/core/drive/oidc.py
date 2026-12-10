"""
OIDC consent of the `direct` Drive mode (doc 06 §3): the user signs in again at the IdP with
`offline_access` so Forms gets a refresh token it can use without the user, plus the helpers to
exchange the code, check who the tokens belong to and revoke them.
"""

import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.utils import timezone

import requests
from mozilla_django_oidc.utils import generate_code_challenge

logger = logging.getLogger(__name__)

TIMEOUT = (10, 30)
CALLBACK_PATH = "/api/v1.0/drive/callback/"


class ConsentError(Exception):
    """The consent failed; `code` is the `drive_error` shown to the user."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def scopes():
    """Scopes asked for: the refresh token and whatever the IdP needs to call Drive."""
    extra = (settings.DRIVE_OIDC_EXTRA_SCOPES or "").split()
    return " ".join(["openid", "offline_access", *extra])


def build_authorization_request(redirect_uri):
    """Return `(url, session_data)` of the authorization request; keep the data in the session."""
    state = secrets.token_urlsafe(32)
    params = {
        "response_type": "code",
        "client_id": settings.OIDC_RP_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "scope": scopes(),
        "state": state,
        "prompt": "consent",
    }
    data = {"state": state}
    if settings.OIDC_USE_PKCE:
        verifier = secrets.token_urlsafe(settings.OIDC_PKCE_CODE_VERIFIER_SIZE)[
            : settings.OIDC_PKCE_CODE_VERIFIER_SIZE
        ]
        params["code_challenge"] = generate_code_challenge(verifier, "S256")
        params["code_challenge_method"] = "S256"
        data["code_verifier"] = verifier
    separator = "&" if "?" in settings.OIDC_OP_AUTHORIZATION_ENDPOINT else "?"
    return f"{settings.OIDC_OP_AUTHORIZATION_ENDPOINT}{separator}{urlencode(params)}", data


def exchange_code(code, redirect_uri, code_verifier=None):
    """Trade the authorization code for tokens; return the answer of the IdP."""
    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
        "client_id": settings.OIDC_RP_CLIENT_ID,
        "client_secret": settings.OIDC_RP_CLIENT_SECRET,
    }
    if code_verifier:
        payload["code_verifier"] = code_verifier
    try:
        response = requests.post(settings.OIDC_OP_TOKEN_ENDPOINT, data=payload, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or not data.get("access_token"):
            raise ValueError("no access token in the answer")
    except (requests.RequestException, ValueError) as error:
        logger.warning("Drive consent: code exchange failed: %s", error)
        raise ConsentError("drive_connect_failed") from error
    if not data.get("refresh_token"):
        raise ConsentError("drive_no_offline_access")
    return data


def fetch_subject(access_token):
    """The `sub` of the user the access token belongs to."""
    try:
        response = requests.get(
            settings.OIDC_OP_USER_ENDPOINT,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        # Some IdPs answer with a signed JWT; those are not supported here.
        return response.json().get("sub")
    except (requests.RequestException, ValueError, AttributeError) as error:
        logger.warning("Drive consent: userinfo failed: %s", error)
        raise ConsentError("drive_connect_failed") from error


def token_expiry(data):
    """When the access token of a token answer expires."""
    try:
        seconds = int(data.get("expires_in", 60))
    except (TypeError, ValueError):
        seconds = 60
    return timezone.now() + timedelta(seconds=seconds)


def revoke_refresh_token(refresh_token):
    """Best effort RFC 7009 revocation, when the IdP has an endpoint for it."""
    endpoint = settings.DRIVE_OIDC_REVOCATION_ENDPOINT
    if not endpoint or not refresh_token:
        return
    try:
        requests.post(
            endpoint,
            data={
                "token": refresh_token,
                "token_type_hint": "refresh_token",
                "client_id": settings.OIDC_RP_CLIENT_ID,
                "client_secret": settings.OIDC_RP_CLIENT_SECRET,
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as error:
        logger.warning("Drive token revocation failed: %s", error)
