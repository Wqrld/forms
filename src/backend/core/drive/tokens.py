"""
Access tokens of a `DriveConnection` (doc 06 §3): cached, refreshed with the offline refresh token.

Refreshes of one user are serialised by a cache lock, because an IdP that rotates refresh tokens
rejects the second of two concurrent refreshes with the same token.
"""

import time
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

import requests

from .errors import DriveAuthError, DriveError

# A cached token must still be valid for this long to be used.
MIN_VALIDITY = timedelta(seconds=60)
LOCK_TIMEOUT = 30
LOCK_WAIT = 10
LOCK_POLL = 0.2
TIMEOUT = (10, 30)


def lock_key(user_id):
    """Held while the token of the user is refreshed."""
    return f"drive-token:{user_id}"


def is_fresh(connection):
    """Whether the cached access token can still be used."""
    return bool(
        connection.access_token
        and connection.access_token_expires_at
        and connection.access_token_expires_at > timezone.now() + MIN_VALIDITY
    )


def request_token(connection):
    """Exchange the refresh token for new tokens at the IdP."""
    try:
        response = requests.post(
            settings.OIDC_OP_TOKEN_ENDPOINT,
            data={
                "grant_type": "refresh_token",
                "refresh_token": connection.refresh_token,
                "client_id": settings.OIDC_RP_CLIENT_ID,
                "client_secret": settings.OIDC_RP_CLIENT_SECRET,
            },
            timeout=TIMEOUT,
        )
    except requests.RequestException as error:
        raise DriveError() from error
    if response.status_code in (400, 401):
        try:
            error_code = response.json().get("error")
        except ValueError:
            error_code = None
        if error_code in ("invalid_grant", "invalid_client", "unauthorized_client"):
            raise DriveAuthError()
        raise DriveError()
    try:
        response.raise_for_status()
        data = response.json()
        return data["access_token"], data
    except (requests.RequestException, ValueError, KeyError) as error:
        raise DriveError() from error


def refresh(connection):
    """Refresh the tokens and persist them, the rotated refresh token included."""
    access_token, data = request_token(connection)
    now = timezone.now()
    connection.access_token = access_token
    connection.access_token_expires_at = now + timedelta(seconds=int(data.get("expires_in", 60)))
    if data.get("refresh_token"):
        connection.refresh_token = data["refresh_token"]
    connection.last_used_at = now
    connection.save(
        update_fields=[
            "access_token",
            "access_token_expires_at",
            "refresh_token",
            "last_used_at",
            "updated_at",
        ]
    )
    return access_token


def get_access_token(connection, stale_token=None):
    """
    A valid access token of the connection. `stale_token` is a token Drive just rejected: it is
    replaced even if it looks valid (unless another worker already did).
    """
    if is_fresh(connection) and connection.access_token != stale_token:
        return connection.access_token

    key = lock_key(connection.user_id)
    deadline = time.monotonic() + LOCK_WAIT
    while not cache.add(key, 1, LOCK_TIMEOUT):
        if time.monotonic() > deadline:
            raise DriveError()
        time.sleep(LOCK_POLL)
    try:
        # Another worker may have refreshed while this one waited for the lock.
        connection.refresh_from_db()
        if not connection.is_active:
            raise DriveAuthError()
        if is_fresh(connection) and connection.access_token != stale_token:
            return connection.access_token
        return refresh(connection)
    finally:
        cache.delete(key)
