"""Test the sync of the responses spreadsheets (core.drive.sync)."""

from datetime import timedelta
from io import BytesIO
from unittest import mock

from django.core import mail
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.utils import timezone

import pytest
from openpyxl import load_workbook
from rest_framework.test import APIClient

from core import factories, models
from core.drive import sync
from core.drive.client import DriveError, DriveLockedError, FakeDriveClient

pytestmark = pytest.mark.django_db


@pytest.fixture(name="link")
def link_fixture(form, django_capture_on_commit_callbacks):
    """A spreadsheet created by the owner of the form, in sync."""
    owner = factories.UserFactory(language="en-us")
    factories.FormAccessFactory(form=form, user=owner, role="owner")
    factories.DriveConnectionFactory(user=owner)
    link = models.DriveSpreadsheetLink.objects.create(
        form=form, owner=owner, dirty_since=timezone.now()
    )
    with django_capture_on_commit_callbacks(execute=True):
        sync.sync_form(form.pk)
    link.refresh_from_db()
    assert link.status == "active"
    mail.outbox.clear()
    return link


def names(link):
    """Values of the "Name" column of the file."""
    with default_storage.open(FakeDriveClient.get_key(link.drive_item_id)) as file:
        sheet = load_workbook(BytesIO(file.read())).worksheets[0]
    return [row[3] for row in sheet.iter_rows(min_row=2, values_only=True)]


def submit(form, name):
    """Respond through the public API."""
    return APIClient().post(
        f"/api/v1.0/public/forms/{form.slug}/responses/",
        {"version": form.current_version.number, "answers": {form.name_id: name}},
        format="json",
    )


def test_drive_sync_on_submit(form, link, django_capture_on_commit_callbacks):
    """A new response is written to the file."""
    with django_capture_on_commit_callbacks(execute=True):
        response = submit(form, "Bob")
    assert response.status_code == 201, response.content

    link.refresh_from_db()
    assert names(link) == ["Ann", "Bob"]
    assert link.dirty_since is None
    assert link.last_synced_response_count == 2


def test_drive_sync_debounced(link):
    """Changes while a sync is pending join it: one task for many responses."""
    with mock.patch.object(sync.sync_drive_sheet, "apply_async") as apply_async:
        sync.schedule_sync(link.form_id)
        sync.schedule_sync(link.form_id)
    apply_async.assert_called_once_with((str(link.form_id),), countdown=30)


def test_drive_sync_on_delete_and_publish(link, django_capture_on_commit_callbacks):
    """Deleting responses and publishing rewrite the file."""
    form = link.form
    client = APIClient()
    client.force_authenticate(link.owner)

    with django_capture_on_commit_callbacks(execute=True):
        client.post(f"/api/v1.0/forms/{form.id}/responses/delete-all/")
    assert names(link) == []

    factories.QuestionFactory(form=form, title="Age")
    form.has_unpublished_changes = True
    form.save()
    with django_capture_on_commit_callbacks(execute=True):
        assert client.post(f"/api/v1.0/forms/{form.id}/publish/").status_code == 200
    with default_storage.open(FakeDriveClient.get_key(link.drive_item_id)) as file:
        header = next(load_workbook(BytesIO(file.read())).worksheets[0].values)
    assert header[3:] == ("Name", "Age")


def test_drive_sync_change_during_sync(link):
    """A change made while the file is written keeps the link dirty and syncs again."""
    later = timezone.now() + timedelta(minutes=1)
    models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(dirty_since=later)

    with mock.patch.object(sync, "schedule_sync") as schedule:
        sync.sync_form(link.form_id)

    link.refresh_from_db()
    assert link.dirty_since == later
    schedule.assert_called_once_with(link.form_id)


def test_drive_sync_locked_by_another_worker(link):
    """A sync already running makes the next one wait for it."""
    cache.add(sync.lock_key(link.form_id), 1)
    with (
        mock.patch.object(sync, "_sync") as run,
        mock.patch.object(sync, "schedule_sync") as schedule,
    ):
        sync.sync_form(link.form_id)
    run.assert_not_called()
    schedule.assert_called_once_with(link.form_id)


def test_drive_sync_failure_retried_then_paused(link, settings, django_capture_on_commit_callbacks):
    """Failures are retried with a backoff, then the link pauses and the owner gets one mail."""
    settings.DRIVE_SYNC_MAX_FAILURES = 3
    with (
        mock.patch.object(FakeDriveClient, "update_content", side_effect=DriveLockedError),
        mock.patch.object(sync, "retry_later") as retry,
        django_capture_on_commit_callbacks(execute=True),
    ):
        for _ in range(3):
            sync.sync_form(link.form_id)

    assert [call.args[1] for call in retry.call_args_list] == [1, 2]
    link.refresh_from_db()
    assert (link.status, link.last_error, link.consecutive_failures) == (
        "paused",
        "drive_file_locked",
        3,
    )
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [link.owner.email]
    # A paused link is not synced any more.
    with mock.patch.object(FakeDriveClient, "update_content") as update:
        sync.sync_form(link.form_id)
    update.assert_not_called()


def test_drive_sync_backoff():
    """1, 2, 4… minutes, at most 30."""
    with mock.patch.object(sync, "schedule_sync") as schedule:
        for failures in (1, 2, 3, 10):
            sync.retry_later("f", failures)
    assert [call.kwargs["countdown"] for call in schedule.call_args_list] == [60, 120, 240, 1800]


def test_drive_sync_file_deleted(link, django_capture_on_commit_callbacks):
    """A file deleted in Drive breaks the link."""
    default_storage.delete(FakeDriveClient.get_key(link.drive_item_id))

    with django_capture_on_commit_callbacks(execute=True):
        sync.sync_form(link.form_id)

    link.refresh_from_db()
    assert (link.status, link.last_error) == ("broken", "drive_file_not_found")
    assert len(mail.outbox) == 1


def test_drive_sync_too_large(link, settings, django_capture_on_commit_callbacks):
    """A file larger than Drive accepts pauses the link."""
    settings.DRIVE_MAX_FILE_SIZE = 10

    with django_capture_on_commit_callbacks(execute=True):
        sync.sync_form(link.form_id)

    link.refresh_from_db()
    assert (link.status, link.last_error) == ("paused", "drive_file_too_large")


def test_drive_sync_revoked_connection(link, django_capture_on_commit_callbacks):
    """A revoked connection pauses every link of its user, with one mail; reconnecting resumes."""
    other = factories.DriveSpreadsheetLinkFactory(owner=link.owner, connected=False)
    factories.FormAccessFactory(form=other.form, user=link.owner, role="owner")
    connection = link.owner.drive_connection
    connection.status = "revoked"
    connection.save()

    with django_capture_on_commit_callbacks(execute=True):
        sync.sync_form(link.form_id)

    assert set(models.DriveSpreadsheetLink.objects.values_list("status", "last_error")) == {
        ("paused", "drive_connection_revoked")
    }
    assert len(mail.outbox) == 1
    assert "2 responses spreadsheets" in mail.outbox[0].body

    client = APIClient()
    client.force_authenticate(link.owner)
    with (
        mock.patch.object(FakeDriveClient, "update_content") as update,
        django_capture_on_commit_callbacks(execute=True),
    ):
        response = client.get("/api/v1.0/drive/connect/?returnTo=http://localhost:8700/x")
    assert response.status_code == 302
    assert update.call_count == 2


def test_drive_sync_owner_lost_access(link):
    """The owner losing their access pauses the link, without a mail."""
    models.FormAccess.objects.filter(user=link.owner).delete()

    sync.sync_form(link.form_id)

    link.refresh_from_db()
    assert (link.status, link.last_error) == ("paused", "drive_owner_lost_access")
    assert not mail.outbox


def test_drive_sync_deleted_form(link):
    """A trashed form is not synced, and stays dirty for when it is restored."""
    link.form.soft_delete()
    sync.mark_dirty(link.form_id)

    with mock.patch.object(FakeDriveClient, "update_content") as update:
        sync.sync_form(link.form_id)

    update.assert_not_called()
    link.refresh_from_db()
    assert link.dirty_since is not None


def test_drive_sync_safety_net(link):
    """The beat task syncs the links left dirty for more than 5 minutes."""
    fresh = factories.DriveSpreadsheetLinkFactory(dirty_since=timezone.now())
    paused = factories.DriveSpreadsheetLinkFactory(
        status="paused", dirty_since=timezone.now() - timedelta(hours=1)
    )
    models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(
        dirty_since=timezone.now() - timedelta(minutes=6)
    )

    with mock.patch.object(sync, "schedule_sync") as schedule:
        sync.sync_dirty_drive_sheets()

    schedule.assert_called_once_with(link.form_id, countdown=0)
    assert fresh.pk and paused.pk


def test_drive_sync_unexpected_error_is_retried(link):
    """Any DriveError is retried."""
    with (
        mock.patch.object(FakeDriveClient, "update_content", side_effect=DriveError),
        mock.patch.object(sync, "retry_later") as retry,
    ):
        sync.sync_form(link.form_id)
    retry.assert_called_once_with(link.form_id, 1)
    link.refresh_from_db()
    assert (link.status, link.last_error) == ("error", "drive_unavailable")
