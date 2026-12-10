"""
One-way sync of the responses of a form to its spreadsheet in Drive (doc 06 §5).

Every change marks the link dirty and schedules one debounced sync, which rewrites the whole file.
Failures are retried with a backoff; after `DRIVE_SYNC_MAX_FAILURES` in a row, or when retrying
cannot help (revoked connection, deleted file, file too large), the link stops and its owner gets
one email.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from django.utils.translation import override

from celery import shared_task

from core import models
from core.tasks.mail import send_drive_sync_failed

from .client import (
    DriveAuthError,
    DriveError,
    DriveNotFoundError,
    DriveTooLargeError,
    get_drive_client,
)
from .workbook import MIMETYPES, build_workbook

logger = logging.getLogger(__name__)

Status = models.DriveLinkStatusChoices
# Links a sync may write to (the others wait for their owner).
SYNCABLE = (Status.SYNCING, Status.ACTIVE, Status.ERROR)
# Longest wait between two retries, in seconds.
MAX_BACKOFF = 30 * 60
LOCK_TIMEOUT = 10 * 60


def pending_key(form_id):
    """Set while a sync of the form is scheduled: the next changes join it."""
    return f"drive-sync-pending:{form_id}"


def lock_key(form_id):
    """Held while a sync of the form runs."""
    return f"drive-sync-lock:{form_id}"


def schedule_sync(form_id, countdown=None):
    """Queue a sync of the form, unless one is already waiting."""
    countdown = settings.DRIVE_SYNC_DEBOUNCE_SECONDS if countdown is None else countdown
    if cache.add(pending_key(form_id), 1, countdown + LOCK_TIMEOUT):
        sync_drive_sheet.apply_async((str(form_id),), countdown=countdown)


def retry_later(form_id, failures):
    """Retry a failed sync with an exponential backoff: 1, 2, 4… minutes, at most 30."""
    schedule_sync(form_id, countdown=min(60 * 2 ** max(failures - 1, 0), MAX_BACKOFF))


def mark_dirty(form_id):
    """
    Record that the responses or questions of the form changed. Call it inside the transaction
    of the change: the sync is scheduled once it is committed.
    """
    links = models.DriveSpreadsheetLink.objects.filter(form_id=form_id)
    links.filter(dirty_since__isnull=True).update(dirty_since=timezone.now())
    if links.filter(status__in=SYNCABLE).exists():
        transaction.on_commit(lambda: schedule_sync(form_id))


def sync_form(form_id):
    """Run one sync of the spreadsheet of the form, if nothing else is writing it."""
    cache.delete(pending_key(form_id))
    if not cache.add(lock_key(form_id), 1, LOCK_TIMEOUT):
        schedule_sync(form_id)  # another worker is writing it: come back after it
        return
    try:
        _sync(form_id)
    finally:
        cache.delete(lock_key(form_id))


def _sync(form_id):
    link = (
        models.DriveSpreadsheetLink.objects.select_related("form", "owner")
        .filter(form_id=form_id)
        .first()
    )
    if link is None or link.status not in SYNCABLE:
        return
    form = link.form
    if form.deleted_at or form.hard_deleted_at:
        return  # kept dirty: the sync resumes if the form is restored
    if not form.get_abilities(link.owner)["drive_link_manage"]:
        _stop(link, Status.PAUSED, "drive_owner_lost_access", notify=False)
        return

    started = timezone.now()
    models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(status=Status.SYNCING)
    connection = models.DriveConnection.objects.filter(user=link.owner).first()
    try:
        if connection is None:
            raise DriveAuthError()
        client = get_drive_client(connection)
        with override(link.owner.language or settings.LANGUAGE_CODE):
            content = build_workbook(form, link.file_format, link.owner.timezone)
            mimetype = MIMETYPES[link.file_format]
            if link.drive_item_id:
                client.update_content(link.drive_item_id, content, mimetype)
            else:
                link.drive_parent_id = link.drive_parent_id or client.get_or_create_folder()
                link.drive_item_id = client.create_file(
                    link.drive_parent_id, link.filename, content, mimetype
                )
    except DriveAuthError:
        revoke_connection(connection, link.owner)
    except (DriveNotFoundError, DriveTooLargeError) as error:
        status = Status.BROKEN if isinstance(error, DriveNotFoundError) else Status.PAUSED
        _stop(link, status, error.code)
    except DriveError as error:
        _fail(link, error)
    else:
        _succeed(link, form, started)


def _succeed(link, form, started):
    link.status = Status.ACTIVE
    link.last_synced_at = timezone.now()
    link.last_synced_response_count = form.response_count
    link.last_error = ""
    link.consecutive_failures = 0
    link.save(
        update_fields=[
            "drive_item_id",
            "drive_parent_id",
            "status",
            "last_synced_at",
            "last_synced_response_count",
            "last_error",
            "consecutive_failures",
            "updated_at",
        ]
    )
    # A change made while the file was written is not in it: keep it dirty and sync again.
    links = models.DriveSpreadsheetLink.objects.filter(pk=link.pk)
    if not links.filter(dirty_since__lte=started).update(dirty_since=None):
        if links.filter(dirty_since__isnull=False).exists():
            schedule_sync(link.form_id)


def _fail(link, error):
    failures = link.consecutive_failures + 1
    if failures >= settings.DRIVE_SYNC_MAX_FAILURES:
        _stop(link, Status.PAUSED, error.code, failures=failures)
        return
    logger.info("Drive sync of form %s failed (%s), retrying", link.form_id, error.code)
    models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(
        status=Status.ERROR, last_error=error.code, consecutive_failures=failures
    )
    retry_later(link.form_id, failures)


def _stop(link, status, code, failures=None, notify=True):
    """Stop syncing until a user acts, and tell the owner once."""
    models.DriveSpreadsheetLink.objects.filter(pk=link.pk).update(
        status=status,
        last_error=code,
        consecutive_failures=failures if failures is not None else link.consecutive_failures,
    )
    if notify:
        _notify(link.owner_id, link.form_id, code)


def revoke_connection(connection, user, notify=True):
    """The token of the user no longer works: pause all their links and tell them once."""
    if connection is not None and connection.is_active:
        connection.status = models.DriveConnectionStatusChoices.REVOKED
        connection.save(update_fields=["status", "updated_at"])
    paused = list(
        models.DriveSpreadsheetLink.objects.filter(owner=user, status__in=SYNCABLE).values_list(
            "form_id", flat=True
        )
    )
    models.DriveSpreadsheetLink.objects.filter(owner=user, status__in=SYNCABLE).update(
        status=Status.PAUSED, last_error=DriveAuthError.code
    )
    if paused and notify:
        _notify(user.pk, paused[0], DriveAuthError.code, count=len(paused))


def resume_revoked_links(user):
    """After the user connected Drive again, resume the links the revoked token paused."""
    links = models.DriveSpreadsheetLink.objects.filter(
        owner=user, status=Status.PAUSED, last_error=DriveAuthError.code
    )
    form_ids = list(links.values_list("form_id", flat=True))
    links.update(status=Status.ERROR, consecutive_failures=0)
    for form_id in form_ids:
        transaction.on_commit(lambda form_id=form_id: schedule_sync(form_id, countdown=0))


def _notify(user_id, form_id, code, count=1):
    transaction.on_commit(
        lambda: send_drive_sync_failed.delay(str(user_id), str(form_id), code, count)
    )


def dirty_links_to_sync():
    """Links left dirty for a while (a lost task, a restarted worker): the beat safety net."""
    return models.DriveSpreadsheetLink.objects.filter(
        status__in=SYNCABLE,
        dirty_since__lt=timezone.now() - timedelta(minutes=5),
        form__deleted_at__isnull=True,
        form__hard_deleted_at__isnull=True,
    ).values_list("form_id", flat=True)


@shared_task(ignore_result=True)
def sync_drive_sheet(form_id):
    """Create or rewrite the spreadsheet of the form."""
    sync_form(form_id)


@shared_task(ignore_result=True)
def sync_dirty_drive_sheets():
    """Safety net (Celery beat): schedule the syncs of the links left dirty."""
    for form_id in dirty_links_to_sync():
        schedule_sync(form_id, countdown=0)
