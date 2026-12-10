"""Test the offline-access consent of the `direct` Drive mode: `/drive/connect/` and callback."""

from urllib.parse import parse_qs, urlsplit

import pytest
import requests
import responses
from rest_framework.test import APIClient

from core import factories, models

pytestmark = pytest.mark.django_db

AUTHORIZE = "https://idp.example.org/authorize"
TOKEN = "https://idp.example.org/token"
USERINFO = "https://idp.example.org/userinfo"
REVOKE = "https://idp.example.org/revoke"
CALLBACK = "http://testserver/api/v1.0/drive/callback/"


@pytest.fixture(autouse=True)
def direct_settings(settings):
    """Direct mode with an IdP that does not exist."""
    settings.DRIVE_AUTH_MODE = "direct"
    settings.OIDC_OP_AUTHORIZATION_ENDPOINT = AUTHORIZE
    settings.OIDC_OP_TOKEN_ENDPOINT = TOKEN
    settings.OIDC_OP_USER_ENDPOINT = USERINFO
    settings.OIDC_RP_CLIENT_ID = "forms"
    settings.OIDC_RP_CLIENT_SECRET = "s3cret"
    settings.OIDC_USE_PKCE = False
    settings.DRIVE_OIDC_EXTRA_SCOPES = ""
    settings.DRIVE_OIDC_REVOCATION_ENDPOINT = None
    return settings


@pytest.fixture(name="user")
def user_fixture():
    """The signed-in user."""
    return factories.UserFactory(sub="user-sub")


@pytest.fixture(name="client")
def client_fixture(user):
    """A signed-in client (session based, so the consent state survives between requests)."""
    client = APIClient()
    client.force_login(user)
    return client


def start(client, return_to="/forms/1"):
    """Start the consent; return the parameters sent to the IdP."""
    response = client.get("/api/v1.0/drive/connect/", {"returnTo": return_to})
    assert response.status_code == 302
    return response, {k: v[0] for k, v in parse_qs(urlsplit(response["Location"]).query).items()}


def token_answer(**extra):
    """A token endpoint answer."""
    return {
        "access_token": "new-access",
        "refresh_token": "new-refresh",
        "expires_in": 300,
        "scope": "openid offline_access",
        **extra,
    }


def test_api_drive_connect_direct_anonymous():
    """Anonymous users are refused."""
    assert APIClient().get("/api/v1.0/drive/connect/").status_code == 401
    assert APIClient().get("/api/v1.0/drive/callback/").status_code == 401


def test_api_drive_connect_direct_redirects_to_idp(client, settings):
    """The user is sent to the IdP to consent to offline access, with a state kept in session."""
    settings.DRIVE_OIDC_EXTRA_SCOPES = " drive "
    response, params = start(client)

    assert response["Location"].startswith(f"{AUTHORIZE}?")
    assert params["response_type"] == "code"
    assert params["client_id"] == "forms"
    assert params["redirect_uri"] == CALLBACK
    assert params["scope"] == "openid offline_access drive"
    assert params["prompt"] == "consent"
    assert "code_challenge" not in params
    stored = client.session["drive_connect"]
    assert stored == {"state": params["state"], "return_to": "/forms/1"}
    assert not models.DriveConnection.objects.exists()


def test_api_drive_connect_direct_pkce(client, settings):
    """With PKCE the challenge is sent and the verifier kept in session."""
    settings.OIDC_USE_PKCE = True
    _response, params = start(client)

    assert params["code_challenge_method"] == "S256"
    verifier = client.session["drive_connect"]["code_verifier"]
    assert len(verifier) >= 43
    assert params["code_challenge"] != verifier


def test_api_drive_connect_direct_unsafe_return_to(client, settings):
    """An unsafe `returnTo` is replaced when starting."""
    settings.LOGIN_REDIRECT_URL = "/home"
    start(client, "https://evil.example.org/")
    assert client.session["drive_connect"]["return_to"] == "/home"


@responses.activate
def test_api_drive_callback_success(client, user, settings):
    """The tokens are stored encrypted, paused links resume, and the user goes back."""
    settings.OIDC_USE_PKCE = True
    link = factories.DriveSpreadsheetLinkFactory(
        owner=user, status="paused", last_error="drive_connection_revoked"
    )
    models.DriveConnection.objects.filter(user=user).update(status="revoked")
    _response, params = start(client)
    responses.post(TOKEN, json=token_answer())
    responses.get(USERINFO, json={"sub": "user-sub"})

    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    assert response.status_code == 302
    assert response["Location"] == "/forms/1"
    connection = models.DriveConnection.objects.get(user=user)
    assert connection.is_active
    assert (connection.refresh_token, connection.access_token) == ("new-refresh", "new-access")
    assert connection.scopes == "openid offline_access"
    assert connection.access_token_expires_at is not None
    link.refresh_from_db()
    assert link.status != "paused"

    body = parse_qs(responses.calls[0].request.body)
    assert body["grant_type"] == ["authorization_code"]
    assert body["code"] == ["abc"]
    assert body["redirect_uri"] == [CALLBACK]
    assert body["client_secret"] == ["s3cret"]
    assert body["code_verifier"][0]
    assert responses.calls[1].request.headers["Authorization"] == "Bearer new-access"
    assert "drive_connect" not in client.session


@responses.activate
def test_api_drive_callback_state_mismatch(client):
    """A wrong state is refused without calling the IdP."""
    start(client)
    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": "other"})

    assert response["Location"] == "/forms/1?drive_error=drive_connect_failed"
    assert len(responses.calls) == 0
    assert not models.DriveConnection.objects.exists()


def test_api_drive_callback_without_session(client):
    """A callback nobody asked for is refused."""
    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": "x"})
    assert response.status_code == 302
    assert "drive_error=drive_connect_failed" in response["Location"]


def test_api_drive_callback_state_is_single_use(client):
    """The state is consumed by the first callback."""
    _response, params = start(client)
    client.get("/api/v1.0/drive/callback/", {"error": "access_denied", "state": params["state"]})
    assert "drive_connect" not in client.session


def test_api_drive_callback_access_denied(client):
    """The user refused at the IdP."""
    _response, params = start(client)
    response = client.get(
        "/api/v1.0/drive/callback/", {"error": "access_denied", "state": params["state"]}
    )
    assert response["Location"] == "/forms/1?drive_error=access_denied"


def test_api_drive_callback_other_error_and_missing_code(client):
    """Other IdP errors and a missing code are a generic failure."""
    _response, params = start(client, "/forms/1?tab=responses")
    response = client.get(
        "/api/v1.0/drive/callback/", {"error": "server_error", "state": params["state"]}
    )
    assert response["Location"] == "/forms/1?tab=responses&drive_error=drive_connect_failed"

    _response, params = start(client)
    response = client.get("/api/v1.0/drive/callback/", {"state": params["state"]})
    assert response["Location"] == "/forms/1?drive_error=drive_connect_failed"


@responses.activate
def test_api_drive_callback_no_refresh_token(client):
    """An IdP that does not grant offline access is reported."""
    _response, params = start(client)
    answer = token_answer()
    del answer["refresh_token"]
    responses.post(TOKEN, json=answer)

    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    assert response["Location"] == "/forms/1?drive_error=drive_no_offline_access"
    assert not models.DriveConnection.objects.exists()


@responses.activate
def test_api_drive_callback_wrong_account(client):
    """Tokens of another account are not stored."""
    _response, params = start(client)
    responses.post(TOKEN, json=token_answer())
    responses.get(USERINFO, json={"sub": "someone-else"})

    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    assert response["Location"] == "/forms/1?drive_error=drive_wrong_account"
    assert not models.DriveConnection.objects.exists()


@responses.activate
@pytest.mark.parametrize("status", [400, 500])
def test_api_drive_callback_token_endpoint_error(client, status):
    """A failing token endpoint is a generic failure."""
    _response, params = start(client)
    responses.post(TOKEN, json={"error": "invalid_grant"}, status=status)

    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    assert response["Location"] == "/forms/1?drive_error=drive_connect_failed"
    assert not models.DriveConnection.objects.exists()


@responses.activate
def test_api_drive_callback_userinfo_error(client):
    """A failing userinfo endpoint stores nothing."""
    _response, params = start(client)
    responses.post(TOKEN, json=token_answer())
    responses.get(USERINFO, status=500)

    response = client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    assert response["Location"] == "/forms/1?drive_error=drive_connect_failed"
    assert not models.DriveConnection.objects.exists()


@responses.activate
def test_api_drive_callback_replaces_connection(client, user):
    """Connecting again replaces the tokens of the existing connection."""
    factories.DriveConnectionFactory(user=user, refresh_token="old", status="revoked")
    _response, params = start(client)
    responses.post(TOKEN, json=token_answer())
    responses.get(USERINFO, json={"sub": "user-sub"})

    client.get("/api/v1.0/drive/callback/", {"code": "abc", "state": params["state"]})

    connection = models.DriveConnection.objects.get(user=user)
    assert (connection.refresh_token, connection.status) == ("new-refresh", "active")


def test_api_drive_callback_unsafe_return_to_falls_back(client, settings):
    """An unsafe stored `returnTo` is never followed, errors included."""
    settings.LOGIN_REDIRECT_URL = "/home"
    _response, params = start(client, "https://evil.example.org/")
    response = client.get(
        "/api/v1.0/drive/callback/", {"error": "access_denied", "state": params["state"]}
    )
    assert response["Location"] == "/home?drive_error=access_denied"


@responses.activate
def test_api_drive_connection_delete_revokes_token(client, user, settings):
    """Disconnecting revokes the refresh token at the IdP when it can."""
    settings.DRIVE_OIDC_REVOCATION_ENDPOINT = REVOKE
    factories.DriveConnectionFactory(user=user, refresh_token="the-refresh")
    responses.post(REVOKE, status=200)

    assert client.delete("/api/v1.0/drive/connection/").status_code == 204

    body = parse_qs(responses.calls[0].request.body)
    assert body["token"] == ["the-refresh"]
    assert body["token_type_hint"] == ["refresh_token"]
    assert body["client_id"] == ["forms"]
    assert not models.DriveConnection.objects.exists()


@responses.activate
def test_api_drive_connection_delete_revocation_network_error(client, user, settings):
    """A failing revocation does not prevent the disconnection."""
    settings.DRIVE_OIDC_REVOCATION_ENDPOINT = REVOKE
    factories.DriveConnectionFactory(user=user)
    responses.post(REVOKE, body=requests.ConnectionError("down"))

    assert client.delete("/api/v1.0/drive/connection/").status_code == 204
    assert not models.DriveConnection.objects.exists()


@responses.activate
def test_api_drive_connection_delete_without_revocation_endpoint(client, user):
    """Nothing is called when the IdP has no revocation endpoint configured."""
    factories.DriveConnectionFactory(user=user)
    assert client.delete("/api/v1.0/drive/connection/").status_code == 204
    assert len(responses.calls) == 0
