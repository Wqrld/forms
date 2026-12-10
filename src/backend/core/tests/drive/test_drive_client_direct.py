"""Test the direct Drive client and the token handling (core.drive.client, core.drive.tokens)."""

from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

import pytest
import requests
import responses

from core import factories, models
from core.drive import sync, tokens
from core.drive.client import (
    DirectDriveClient,
    DriveAuthError,
    DriveError,
    DriveLockedError,
    DriveNotFoundError,
    DriveTooLargeError,
    get_drive_client,
)

pytestmark = pytest.mark.django_db

API = "http://drive.example.org/external_api/v1.0"
TOKEN_URL = "http://idp.example.org/token"
S3_URL = "http://s3.example.org/bucket/key?X-Amz-Signature=abc"


@pytest.fixture(autouse=True)
def direct_settings(settings):
    """Direct mode against mocked servers."""
    settings.DRIVE_AUTH_MODE = "direct"
    settings.DRIVE_API_URL = API
    settings.OIDC_OP_TOKEN_ENDPOINT = TOKEN_URL
    settings.OIDC_RP_CLIENT_ID = "forms"
    settings.OIDC_RP_CLIENT_SECRET = "secret"
    cache.clear()
    return settings


@pytest.fixture(name="connection")
def connection_fixture():
    """A connection with a cached token valid for an hour."""
    return factories.DriveConnectionFactory(
        refresh_token="refresh-1",
        access_token="access-1",
        access_token_expires_at=timezone.now() + timedelta(hours=1),
    )


def mock_refresh(**body):
    """The IdP answers a refresh."""
    payload = {"access_token": "access-2", "expires_in": 300, **body}
    return responses.post(TOKEN_URL, json=payload)


def test_drive_tokens_cached_token_is_reused(connection):
    """A token valid for more than a minute is not refreshed."""
    assert tokens.get_access_token(connection) == "access-1"
    assert len(responses.calls) == 0


@responses.activate
def test_drive_tokens_refresh_when_expired_and_rotation(connection):
    """An expired token is refreshed and the rotated refresh token is stored."""
    connection.access_token_expires_at = timezone.now() + timedelta(seconds=30)
    connection.save()
    mock_refresh(refresh_token="refresh-2")

    assert tokens.get_access_token(connection) == "access-2"

    sent = responses.calls[0].request.body
    assert "grant_type=refresh_token" in sent
    assert "refresh_token=refresh-1" in sent
    assert "client_id=forms" in sent
    assert "client_secret=secret" in sent
    connection.refresh_from_db()
    assert connection.access_token == "access-2"
    assert connection.refresh_token == "refresh-2"
    assert connection.access_token_expires_at > timezone.now() + timedelta(seconds=200)
    assert connection.last_used_at is not None
    assert cache.get(tokens.lock_key(connection.user_id)) is None


@responses.activate
def test_drive_tokens_refresh_keeps_refresh_token_when_not_rotated(connection):
    """Without a new refresh token, the stored one stays."""
    connection.access_token = ""
    connection.save()
    mock_refresh()
    tokens.get_access_token(connection)
    connection.refresh_from_db()
    assert connection.refresh_token == "refresh-1"


@responses.activate
def test_drive_tokens_invalid_grant(connection):
    """A refused refresh token means the connection is revoked."""
    connection.access_token = ""
    connection.save()
    responses.post(TOKEN_URL, json={"error": "invalid_grant"}, status=400)
    with pytest.raises(DriveAuthError):
        tokens.get_access_token(connection)
    assert cache.get(tokens.lock_key(connection.user_id)) is None


@responses.activate
@pytest.mark.parametrize("failure", [{"status": 500}, {"body": requests.ConnectionError()}])
def test_drive_tokens_idp_unavailable(connection, failure):
    """Network errors and 5xx at the IdP are retried later."""
    connection.access_token = ""
    connection.save()
    responses.post(TOKEN_URL, **failure)
    with pytest.raises(DriveError) as excinfo:
        tokens.get_access_token(connection)
    assert not isinstance(excinfo.value, DriveAuthError)


@responses.activate
def test_drive_tokens_lock_held_by_another_worker(connection):
    """While another worker refreshes, wait and use the token it stored."""
    connection.access_token = ""
    connection.save()
    key = tokens.lock_key(connection.user_id)
    cache.add(key, 1, 30)

    def other_worker_finishes(_seconds):
        models.DriveConnection.objects.filter(pk=connection.pk).update(
            access_token="access-other",
            access_token_expires_at=timezone.now() + timedelta(hours=1),
        )
        cache.delete(key)

    with mock.patch.object(tokens.time, "sleep", side_effect=other_worker_finishes):
        assert tokens.get_access_token(connection) == "access-other"
    assert len(responses.calls) == 0


def test_drive_tokens_lock_never_released(connection):
    """A lock that stays held makes the sync retry later."""
    connection.access_token = ""
    connection.save()
    cache.add(tokens.lock_key(connection.user_id), 1, 30)
    with (
        mock.patch.object(tokens.time, "sleep"),
        mock.patch.object(tokens, "LOCK_WAIT", -1),
        pytest.raises(DriveError),
    ):
        tokens.get_access_token(connection)


@responses.activate
def test_drive_client_sends_bearer_token(connection):
    """Requests carry the cached token."""
    responses.get(f"{API}/items/", json=[])
    DirectDriveClient(connection)._request("GET", "items/")  # pylint: disable=protected-access
    assert responses.calls[0].request.headers["Authorization"] == "Bearer access-1"


@responses.activate
def test_drive_client_401_refreshes_and_retries_once(connection):
    """A rejected token is replaced and the request sent again."""
    mock_refresh()
    responses.put(f"{API}/items/abc/content/", status=401)
    responses.put(f"{API}/items/abc/content/", status=200, json={})

    DirectDriveClient(connection).update_content("abc", b"data", "text/csv")

    puts = [call.request for call in responses.calls if call.request.method == "PUT"]
    assert [r.headers["Authorization"] for r in puts] == ["Bearer access-1", "Bearer access-2"]


@responses.activate
def test_drive_client_401_twice_is_auth_error(connection):
    """Still refused with a fresh token: the connection is revoked."""
    mock_refresh()
    responses.put(f"{API}/items/abc/content/", status=401)
    with pytest.raises(DriveAuthError):
        DirectDriveClient(connection).update_content("abc", b"data", "text/csv")
    assert len([c for c in responses.calls if c.request.method == "PUT"]) == 2


@responses.activate
@pytest.mark.parametrize(
    "status,body,error",
    [
        (403, {}, DriveNotFoundError),
        (404, {}, DriveNotFoundError),
        (409, {"code": "item_locked"}, DriveLockedError),
        (409, {"code": "other"}, DriveError),
        (413, {}, DriveTooLargeError),
        (400, {"code": "file_size_exceeded"}, DriveTooLargeError),
        (500, {}, DriveError),
    ],
)
def test_drive_client_error_mapping(connection, status, body, error):
    """Drive's answers map to the sync errors."""
    responses.put(f"{API}/items/abc/content/", status=status, json=body)
    with pytest.raises(error) as excinfo:
        DirectDriveClient(connection).update_content("abc", b"data", "text/csv")
    assert type(excinfo.value) is error  # pylint: disable=unidiomatic-typecheck


@responses.activate
def test_drive_client_connection_error(connection):
    """Network errors are retried later."""
    responses.put(f"{API}/items/abc/content/", body=requests.ConnectionError())
    with pytest.raises(DriveError):
        DirectDriveClient(connection).update_content("abc", b"data", "text/csv")


def test_drive_client_too_large_is_refused_before_sending(connection, settings):
    """Nothing is sent when the file exceeds the limit."""
    settings.DRIVE_MAX_FILE_SIZE = 3
    with pytest.raises(DriveTooLargeError):
        DirectDriveClient(connection).update_content("abc", b"data", "text/csv")


@responses.activate
def test_drive_client_update_content(connection):
    """The bytes are sent with their content type."""
    responses.put(f"{API}/items/abc/content/", json={"id": "abc"})
    DirectDriveClient(connection).update_content("abc", b"data", "text/csv")
    request = responses.calls[0].request
    assert request.body == b"data"
    assert request.headers["Content-Type"] == "text/csv"


@responses.activate
def test_drive_client_folder_found(connection):
    """The existing folder is reused (title filter is a substring match: compare exactly)."""
    responses.get(
        f"{API}/items/",
        json={
            "results": [
                {"id": "shared", "main_workspace": False},
                {"id": "ws", "main_workspace": True},
            ],
            "next": None,
        },
    )
    responses.get(
        f"{API}/items/ws/children/",
        json={"results": [{"id": "f0", "title": "Forms old"}, {"id": "f1", "title": "Forms"}]},
    )
    assert DirectDriveClient(connection).get_or_create_folder() == "f1"
    assert not [c for c in responses.calls if c.request.method == "POST"]


@responses.activate
def test_drive_client_folder_created(connection):
    """The folder is created in the main workspace, listing follows the pages."""
    responses.get(
        f"{API}/items/",
        json={"results": [{"id": "shared", "main_workspace": False}], "next": "x"},
    )
    responses.get(
        f"{API}/items/",
        json={"results": [{"id": "ws", "main_workspace": True}], "next": None},
    )
    responses.get(f"{API}/items/ws/children/", json={"results": []})
    responses.post(f"{API}/items/ws/children/", json={"id": "new"}, status=201)

    assert DirectDriveClient(connection).get_or_create_folder() == "new"
    assert responses.calls[-1].request.body == b'{"type": "folder", "title": "Forms"}'


@responses.activate
def test_drive_client_folder_without_workspace(connection):
    """No main workspace: nothing to write to."""
    responses.get(f"{API}/items/", json={"results": [], "next": None})
    with pytest.raises(DriveNotFoundError):
        DirectDriveClient(connection).get_or_create_folder()


@responses.activate
def test_drive_client_create_file(connection):
    """Create the item, upload to the presigned URL, then confirm."""
    responses.post(f"{API}/items/ws/children/", json={"id": "file", "policy": S3_URL}, status=201)
    responses.put(S3_URL, status=200)
    responses.post(f"{API}/items/file/upload-ended/", json={})

    assert DirectDriveClient(connection).create_file("ws", "a.xlsx", b"data", "text/csv") == "file"

    create, upload, ended = (call.request for call in responses.calls)
    assert create.body == b'{"type": "file", "filename": "a.xlsx"}'
    assert upload.url == S3_URL
    assert upload.body == b"data"
    assert upload.headers["x-amz-acl"] == "private"
    assert upload.headers["Content-Type"] == "text/csv"
    assert "Authorization" not in upload.headers
    assert ended.url == f"{API}/items/file/upload-ended/"


@responses.activate
def test_drive_client_create_file_upload_fails(connection):
    """A refused upload is retried later."""
    responses.post(f"{API}/items/ws/children/", json={"id": "file", "policy": S3_URL}, status=201)
    responses.put(S3_URL, status=403)
    with pytest.raises(DriveError):
        DirectDriveClient(connection).create_file("ws", "a.xlsx", b"data", "text/csv")


def test_drive_client_factory(connection, settings):
    """`direct` needs the URLs, revoked connections are refused."""
    assert isinstance(get_drive_client(connection), DirectDriveClient)
    settings.DRIVE_API_URL = None
    with pytest.raises(ImproperlyConfigured):
        get_drive_client(connection)
    settings.DRIVE_API_URL = API
    settings.OIDC_OP_TOKEN_ENDPOINT = None
    with pytest.raises(ImproperlyConfigured):
        get_drive_client(connection)


@responses.activate
def test_drive_sync_form_in_direct_mode(form):
    """A whole sync creates the file, then rewrites it."""
    owner = factories.UserFactory(language="en-us")
    factories.FormAccessFactory(form=form, user=owner, role="owner")
    factories.DriveConnectionFactory(
        user=owner,
        access_token="access-1",
        access_token_expires_at=timezone.now() + timedelta(hours=1),
    )
    link = models.DriveSpreadsheetLink.objects.create(
        form=form, owner=owner, dirty_since=timezone.now()
    )
    responses.get(f"{API}/items/", json={"results": [{"id": "ws", "main_workspace": True}]})
    responses.get(f"{API}/items/ws/children/", json={"results": [{"id": "dir", "title": "Forms"}]})
    responses.post(f"{API}/items/dir/children/", json={"id": "file", "policy": S3_URL}, status=201)
    responses.put(S3_URL)
    responses.post(f"{API}/items/file/upload-ended/", json={})
    responses.put(f"{API}/items/file/content/", json={})

    sync.sync_form(form.pk)
    link.refresh_from_db()
    assert (link.status, link.drive_item_id, link.drive_parent_id) == ("active", "file", "dir")

    link.dirty_since = timezone.now()
    link.save()
    sync.sync_form(form.pk)
    link.refresh_from_db()
    assert link.status == "active"
    assert responses.calls[-1].request.url == f"{API}/items/file/content/"
    assert responses.calls[-1].request.body.startswith(b"PK")  # an xlsx archive
