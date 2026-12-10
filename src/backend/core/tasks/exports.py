"""Asynchronous exports of large response sets."""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from celery import shared_task

from core import exports, models

from .mail import send_export_ready

logger = logging.getLogger(__name__)


def export_file_key(export):
    """Where the file of an export lives in the default storage."""
    return f"exports/{export.form_id}/{export.pk}.{export.format}"


@shared_task(ignore_result=True)
def prepare_export(export_id):
    """Write the file of a pending export, then tell the requester it is ready."""
    export = (
        models.Export.objects.select_related("form")
        .filter(
            pk=export_id,
            status=models.ExportStatusChoices.PENDING,
            form__hard_deleted_at__isnull=True,
        )
        .first()
    )
    if export is None:  # deleted, already handled, or its form is gone
        return

    try:
        write, _content_type = exports.FORMATS[export.format]
        key = export_file_key(export)
        saved_key = default_storage.save(key, ContentFile(write(export.form)))
    except Exception:  # pylint: disable=broad-exception-caught
        logger.exception("Export %s of the form %s failed", export.pk, export.form_id)
        export.status = models.ExportStatusChoices.FAILED
        export.save(update_fields=["status", "updated_at"])  # the row expires like the others
        return

    export.status = models.ExportStatusChoices.DONE
    export.file_key = saved_key
    export.expires_at = timezone.now() + timedelta(hours=settings.FORMS_EXPORT_RETENTION_HOURS)
    export.save(update_fields=["status", "file_key", "expires_at", "updated_at"])
    send_export_ready.delay(str(export.pk))


@shared_task(ignore_result=True)
def delete_expired_exports():
    """Beat task: delete the files and the rows of the exports past their expiry."""
    for export in models.Export.objects.filter(expires_at__lt=timezone.now()):
        if export.file_key:
            try:
                default_storage.delete(export.file_key)
            except OSError:
                logger.exception("Could not delete the export file %s", export.file_key)
                continue  # kept, retried at the next run
        export.delete()
