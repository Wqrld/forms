"""Test the asynchronous export of large sets of responses."""
# pylint: disable=no-member,redefined-outer-name

from datetime import timedelta
from unittest import mock

from django.core import mail
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

import pytest
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.tasks import send_export_ready
from core.tasks.exports import delete_expired_exports, prepare_export
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def async_settings(settings):
    """Every export is asynchronous, files are kept in memory, mails go to locmem."""
    settings.FORMS_EXPORT_ASYNC_THRESHOLD = 1
    settings.FORMS_EXPORT_RETENTION_HOURS = 24
    settings.EMAIL_HOST = "mailcatcher"
    settings.EMAIL_URL_APP = "https://forms.example.org"
    settings.LANGUAGE_CODE = "en-us"
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    }


def request_export(client, form, export_format="csv"):
    """Request an export and run the queued tasks."""
    return client.post(
        f"/api/v1.0/forms/{form.id}/exports/", {"format": export_format}, format="json"
    )


def download(client, form, export_id):
    """Download an export."""
    return client.get(f"/api/v1.0/forms/{form.id}/exports/{export_id}/download/")


def user_of(client):
    """The user a test client is authenticated as."""
    return client.handler._force_user  # pylint: disable=protected-access


def make_export(form, user, **kwargs):
    """A finished export of the form, with its file."""
    export = factories_export(form, user, **kwargs)
    export.file_key = default_storage.save(
        f"exports/{form.id}/{export.pk}.csv", ContentFile(b"#,Name\n1,Ann\n")
    )
    export.save()
    return export


def factories_export(form, user, **kwargs):
    """An export row."""
    defaults = {
        "form": form,
        "requested_by": user,
        "format": "csv",
        "status": models.ExportStatusChoices.DONE,
        "response_count": 2,
        "expires_at": timezone.now() + timedelta(hours=1),
    }
    return models.Export.objects.create(**{**defaults, **kwargs})


def test_api_responses_export_async_queues_over_the_threshold(
    form, django_capture_on_commit_callbacks
):
    """Above the threshold the export is prepared by a worker: 202, then file and mail."""
    client = get_client("owner", form)
    with django_capture_on_commit_callbacks(execute=True):
        response = request_export(client, form)

    assert response.status_code == 202
    export = models.Export.objects.get()
    assert response.json() == {"id": str(export.pk), "status": "pending"}
    export.refresh_from_db()  # the eager task already ran
    assert export.status == "done"
    assert export.file_key == f"exports/{form.id}/{export.pk}.csv"
    assert default_storage.open(export.file_key).read().startswith(b"\xef\xbb\xbf")
    assert export.expires_at > timezone.now() + timedelta(hours=23)
    assert len(mail.outbox) == 1


def test_api_responses_export_async_below_the_threshold(form, settings):
    """Up to the threshold the file is sent in the response, as before."""
    settings.FORMS_EXPORT_ASYNC_THRESHOLD = 2
    client = get_client("owner", form)

    response = request_export(client, form)

    assert response.status_code == 200
    assert response["Content-Disposition"] == 'attachment; filename="poll.csv"'
    assert not models.Export.objects.exists()


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_export_async_matrix(actor, form, django_capture_on_commit_callbacks):
    """Only who can export gets a 202."""
    client = get_client(actor, form)

    with django_capture_on_commit_callbacks(execute=True):
        response = request_export(client, form, "xlsx")

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES, success=202)


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_export_download_matrix(actor, form):
    """Only the requester, if they still can export, downloads the file."""
    client = get_client(actor, form)
    export = make_export(form, user_of(client) or form.creator)

    response = download(client, form, export.pk)

    if actor in CAN_LIST_RESPONSES:
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"#,Name\n1,Ann\n"
        assert response["Content-Disposition"] == 'attachment; filename="poll.csv"'
    else:
        assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)


def test_api_responses_export_download_other_user(form):
    """Another collaborator who can export cannot download somebody else's file."""
    owner_client = get_client("owner", form)
    other_client = get_client("administrator", form)
    export = make_export(form, user_of(owner_client))

    assert download(owner_client, form, export.pk).status_code == 200
    assert download(other_client, form, export.pk).status_code == 404


def test_api_responses_export_download_lost_access(form):
    """Once the requester lost their access, the file is no longer served."""
    client = get_client("editor", form)
    access = models.FormAccess.objects.get(form=form, role="editor")
    export = make_export(form, access.user)
    access.delete()

    assert download(client, form, export.pk).status_code == 403


def test_api_responses_export_download_expired_pending_failed(form):
    """Expired, pending and failed exports are not found; neither are other forms' exports."""
    client = get_client("owner", form)
    owner = user_of(client)
    other_form = factories.FormFactory()

    expired = make_export(form, owner, expires_at=timezone.now() - timedelta(seconds=1))
    pending = factories_export(form, owner, status="pending", file_key="")
    failed = factories_export(form, owner, status="failed", file_key="")
    foreign = make_export(other_form, owner)

    for export in (expired, pending, failed, foreign):
        assert download(client, form, export.pk).status_code == 404


def test_api_responses_export_download_file_missing(form):
    """A file lost from the storage is a 404."""
    client = get_client("owner", form)
    owner = user_of(client)
    export = factories_export(form, owner, file_key="exports/gone.csv")

    assert download(client, form, export.pk).status_code == 404


def test_api_responses_export_download_throttled(form):
    """Downloads use the export throttle."""
    client = get_client("owner", form)
    owner = user_of(client)
    export = make_export(form, owner)

    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"export": "2/hour"}):
        statuses = [download(client, form, export.pk).status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_tasks_export_ready_mail(form, django_capture_on_commit_callbacks):
    """The mail goes once to the requester, in their language, with the download link."""
    client = get_client("owner", form)
    owner = user_of(client)
    owner.language = "fr-fr"
    owner.save()

    with django_capture_on_commit_callbacks(execute=True):
        request_export(client, form, "ods")
    export = models.Export.objects.get()
    send_export_ready(str(export.pk))  # a retry sends nothing more

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [owner.email]
    assert message.subject == "Votre export de « Poll » est prêt"
    link = f"https://forms.example.org/api/v1.0/forms/{form.id}/exports/{export.pk}/download/"
    assert link in message.body
    assert link in message.alternatives[0][0]
    assert "ODS" in message.body
    delivery = models.EmailDelivery.objects.get()
    assert delivery.kind == "export_ready"
    assert delivery.status == "sent"


def test_tasks_export_ready_mail_in_english(form, django_capture_on_commit_callbacks):
    """English subject and text, on one line."""
    client = get_client("owner", form)
    user_of(client).language = "en-us"
    user_of(client).save()
    form.title = "Poll\nwith newline"
    form.save()

    with django_capture_on_commit_callbacks(execute=True):
        request_export(client, form)

    assert mail.outbox[0].subject == "Your export of “Poll with newline” is ready"
    assert "2 responses" in mail.outbox[0].body
    assert "CSV" in mail.outbox[0].body


def test_tasks_export_ready_mail_without_email_host(
    form, settings, django_capture_on_commit_callbacks
):
    """No mail without a mail host, the export still gets done."""
    settings.EMAIL_HOST = ""
    client = get_client("owner", form)

    with django_capture_on_commit_callbacks(execute=True):
        request_export(client, form)

    assert models.Export.objects.get().status == "done"
    assert not mail.outbox


def test_tasks_prepare_export_failure(form):
    """A failing writer marks the export failed and sends no mail."""
    export = factories_export(form, form.creator, status="pending", file_key="")

    failing = {"csv": (mock.Mock(side_effect=RuntimeError("boom")), "text/csv")}
    with mock.patch.dict("core.exports.FORMATS", failing):
        prepare_export(str(export.pk))

    export.refresh_from_db()
    assert export.status == "failed"
    assert export.file_key == ""
    assert not mail.outbox


def test_tasks_prepare_export_skips_done_exports(form):
    """A task run twice does not rewrite the file nor mail again."""
    export = make_export(form, form.creator)

    prepare_export(str(export.pk))

    assert not mail.outbox


def test_tasks_delete_expired_exports(form):
    """The beat task deletes the expired files and rows, and only them."""
    expired = make_export(form, form.creator, expires_at=timezone.now() - timedelta(minutes=1))
    expired_failed = factories_export(
        form,
        form.creator,
        status="failed",
        file_key="",
        expires_at=timezone.now() - timedelta(hours=1),
    )
    kept = make_export(form, form.creator)

    delete_expired_exports()

    assert list(models.Export.objects.all()) == [kept]
    assert not default_storage.exists(expired.file_key)
    assert default_storage.exists(kept.file_key)
    assert not models.Export.objects.filter(pk=expired_failed.pk).exists()
