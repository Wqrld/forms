"""Test the Drive connection endpoints: `/drive/connection/` and `/drive/connect/`."""

from django.db import connection as db_connection

import pytest
from rest_framework.test import APIClient

from core import factories, models

pytestmark = pytest.mark.django_db


def test_api_drive_connection_anonymous():
    """Anonymous users are refused."""
    assert APIClient().get("/api/v1.0/drive/connection/").status_code == 401
    assert APIClient().get("/api/v1.0/drive/connect/").status_code == 401


def test_api_drive_connection_get(settings):
    """The state of the connection of the current user."""
    settings.DRIVE_APP_URL = "https://drive.example.org"
    user = factories.UserFactory()
    client = APIClient()
    client.force_authenticate(user)

    assert client.get("/api/v1.0/drive/connection/").json() == {
        "connected": False,
        "status": None,
        "drive_app_url": "https://drive.example.org",
    }
    factories.DriveConnectionFactory(user=user, status="revoked")
    assert client.get("/api/v1.0/drive/connection/").json()["status"] == "revoked"


def test_api_drive_connect_fake_redirects():
    """The fake mode connects at once and only redirects to allowed hosts."""
    user = factories.UserFactory()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get("/api/v1.0/drive/connect/?returnTo=http://localhost:8700/forms/1")
    assert response.status_code == 302
    assert response["Location"] == "http://localhost:8700/forms/1"
    assert models.DriveConnection.objects.get(user=user).is_active

    response = client.get("/api/v1.0/drive/connect/?returnTo=https://evil.example.org/")
    assert response["Location"] != "https://evil.example.org/"


def test_api_drive_connect_direct_not_implemented(settings):
    """The direct mode is not implemented yet."""
    settings.DRIVE_AUTH_MODE = "direct"
    client = APIClient()
    client.force_authenticate(factories.UserFactory())

    assert client.get("/api/v1.0/drive/connect/").status_code == 404


def test_api_drive_connection_delete():
    """Disconnecting pauses the links of the user, without a mail."""
    link = factories.DriveSpreadsheetLinkFactory()
    client = APIClient()
    client.force_authenticate(link.owner)

    assert client.delete("/api/v1.0/drive/connection/").status_code == 204

    assert not models.DriveConnection.objects.exists()
    link.refresh_from_db()
    assert (link.status, link.last_error) == ("paused", "drive_connection_revoked")


def test_api_drive_connection_tokens_encrypted():
    """Tokens are encrypted at rest."""
    connection = factories.DriveConnectionFactory(refresh_token="secret-refresh-token")

    with db_connection.cursor() as cursor:
        cursor.execute(
            "SELECT refresh_token FROM forms_drive_connection WHERE id = %s", [connection.pk]
        )
        stored = cursor.fetchone()[0]
    assert "secret" not in stored
    connection.refresh_from_db()
    assert connection.refresh_token == "secret-refresh-token"
