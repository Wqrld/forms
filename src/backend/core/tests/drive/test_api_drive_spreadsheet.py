"""Test the responses spreadsheet endpoints: `/forms/{id}/drive-spreadsheet/`."""

from io import BytesIO

from django.core.files.storage import default_storage

import pytest
from openpyxl import load_workbook

from core import factories, models
from core.drive.client import FakeDriveClient
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    CAN_UPDATE,
    expected_status,
    get_client,
)

from .conftest import actor_user

pytestmark = pytest.mark.django_db

CAN_MANAGE_LINK = CAN_UPDATE & CAN_LIST_RESPONSES


def url(form, suffix=""):
    """URL of the spreadsheet of the form."""
    return f"/api/v1.0/forms/{form.id}/drive-spreadsheet/{suffix}"


def read_rows(link):
    """Rows of the Responses sheet of the fake Drive file."""
    with default_storage.open(FakeDriveClient.get_key(link.drive_item_id)) as file:
        workbook = load_workbook(BytesIO(file.read()))
    return [list(row) for row in workbook.worksheets[0].iter_rows(values_only=True)]


@pytest.mark.parametrize("actor", ACTORS)
def test_api_drive_spreadsheet_create_matrix(actor, form, django_capture_on_commit_callbacks):
    """Editors with an explicit access create it, and the file is written at once."""
    client = get_client(actor, form)
    user = actor_user(client)
    if user:
        factories.DriveConnectionFactory(user=user)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(url(form), {"file_format": "xlsx"}, format="json")

    assert response.status_code == expected_status(actor, CAN_MANAGE_LINK, success=201)
    if actor not in CAN_MANAGE_LINK:
        assert not models.DriveSpreadsheetLink.objects.exists()
        return
    link = models.DriveSpreadsheetLink.objects.get(form=form)
    assert link.owner == user
    if actor == "team_editor":
        # Teams are only known in the request (OIDC claims): the worker cannot check them.
        assert (link.status, link.last_error) == ("paused", "drive_owner_lost_access")
        return
    assert link.status == "active"
    assert link.dirty_since is None
    assert link.last_synced_response_count == 1
    assert response.json()["is_owner"] is True
    rows = read_rows(link)
    assert rows[0][0] == "#" and rows[0][3] == "Name"  # translated in the owner's language
    assert rows[1][0] == 1 and rows[1][2:] == ["ann@example.org", "Ann"]


def test_api_drive_spreadsheet_create_not_connected(form):
    """Drive must be connected first."""
    client = get_client("owner", form)

    response = client.post(url(form), {}, format="json")

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "drive_not_connected"


def test_api_drive_spreadsheet_create_exists(form):
    """A form has one spreadsheet; a broken one is replaced."""
    client = get_client("owner", form)
    user = actor_user(client)
    factories.DriveConnectionFactory(user=user)
    link = factories.DriveSpreadsheetLinkFactory(form=form, owner=user, connected=False)

    assert client.post(url(form), {}, format="json").status_code == 400

    link.status = "broken"
    link.save()
    response = client.post(url(form), {"file_format": "ods"}, format="json")

    assert response.status_code == 201
    assert models.DriveSpreadsheetLink.objects.get(form=form).file_format == "ods"


def test_api_drive_spreadsheet_disabled(form, settings):
    """Nothing exists when the integration is disabled."""
    settings.DRIVE_INTEGRATION_ENABLED = False
    client = get_client("owner", form)

    assert client.get(url(form)).status_code == 404


@pytest.mark.parametrize("actor", ACTORS)
def test_api_drive_spreadsheet_retrieve_matrix(actor, form):
    """Who sees the responses sees the status of the spreadsheet."""
    factories.DriveSpreadsheetLinkFactory(form=form)
    client = get_client(actor, form)

    response = client.get(url(form))

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)
    if response.status_code == 200:
        data = response.json()
        assert data["status"] == "active"
        assert data["is_owner"] is False
        assert data["open_url"].endswith(f"/forms/{form.id}/drive-spreadsheet/file/")


def test_api_drive_spreadsheet_retrieve_none(form):
    """404 when the form has no spreadsheet."""
    assert get_client("owner", form).get(url(form)).status_code == 404


def test_api_drive_spreadsheet_retrieve_direct_open_url(form, settings):
    """Outside the fake mode, the file opens in Drive."""
    settings.DRIVE_AUTH_MODE = "direct"
    settings.DRIVE_APP_URL = "https://drive.example.org/"
    link = factories.DriveSpreadsheetLinkFactory(form=form)

    data = get_client("reader", form).get(url(form)).json()

    assert (
        data["open_url"] == f"https://drive.example.org/explorer/items/files/{link.drive_item_id}"
    )


@pytest.mark.parametrize("actor", ACTORS)
def test_api_drive_spreadsheet_destroy_matrix(actor, form):
    """Unlinking keeps the file; it needs the same ability as creating."""
    factories.DriveSpreadsheetLinkFactory(form=form)
    client = get_client(actor, form)

    response = client.delete(url(form))

    assert response.status_code == expected_status(actor, CAN_MANAGE_LINK, success=204)
    assert models.DriveSpreadsheetLink.objects.exists() is (actor not in CAN_MANAGE_LINK)


def test_api_drive_spreadsheet_sync_resumes_paused(form, django_capture_on_commit_callbacks):
    """Sync now rewrites the file and resumes a paused link."""
    client = get_client("owner", form)
    with django_capture_on_commit_callbacks(execute=True):
        factories.DriveConnectionFactory(user=actor_user(client))
        client.post(url(form), {}, format="json")
    link = models.DriveSpreadsheetLink.objects.get()
    link.status, link.consecutive_failures, link.last_error = "paused", 10, "drive_unavailable"
    link.save()

    response = client.post(url(form, "sync/"))

    assert response.status_code == 200
    link.refresh_from_db()
    assert (link.status, link.consecutive_failures, link.last_error) == ("active", 0, "")


def test_api_drive_spreadsheet_sync_broken(form):
    """A broken link cannot be synced: a new spreadsheet is needed."""
    factories.DriveSpreadsheetLinkFactory(form=form, status="broken")

    response = get_client("owner", form).post(url(form, "sync/"))

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "drive_spreadsheet_broken"


def test_api_drive_spreadsheet_sync_owner_disconnected(form):
    """The owner's connection must work."""
    factories.DriveSpreadsheetLinkFactory(form=form, connected=False)

    response = get_client("owner", form).post(url(form, "sync/"))

    assert response.json()["errors"][0]["code"] == "drive_not_connected"


@pytest.mark.parametrize("actor", ACTORS)
def test_api_drive_spreadsheet_file(actor, form, django_capture_on_commit_callbacks):
    """In fake mode the API serves the file, to who may export the responses."""
    owner = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=owner, role="owner")
    factories.DriveConnectionFactory(user=owner)
    owner_client = get_client("anonymous", form)
    owner_client.force_authenticate(owner)
    with django_capture_on_commit_callbacks(execute=True):
        owner_client.post(url(form), {}, format="json")
    client = get_client(actor, form)

    response = client.get(url(form, "file/"))

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)
    if response.status_code == 200:
        assert response["Content-Disposition"] == 'attachment; filename="poll.xlsx"'


def test_api_drive_spreadsheet_file_direct_mode(form, settings):
    """Outside the fake mode there is no file to serve."""
    settings.DRIVE_AUTH_MODE = "direct"
    factories.DriveSpreadsheetLinkFactory(form=form)

    assert get_client("owner", form).get(url(form, "file/")).status_code == 404
