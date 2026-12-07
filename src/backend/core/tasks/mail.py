"""Mail tasks: emails are always sent from a Celery worker, never in the request."""

import logging
import smtplib

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.translation import gettext, override

from celery import shared_task
from lasuite.drf.models.choices import RoleChoices

from core import models

logger = logging.getLogger(__name__)


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_invitation_email(form_id, email, role, sender_id, language=None):
    """Tell `email` it was given the role `role` on a form by the user `sender_id`."""
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    form = models.Form.objects.filter(pk=form_id, hard_deleted_at__isnull=True).first()
    sender = models.User.objects.filter(pk=sender_id).first()
    if form is None or sender is None:  # deleted since the task was queued
        return

    language = language or settings.LANGUAGE_CODE
    sender_name = sender.full_name or sender.email
    sender_label = f"{sender.full_name} ({sender.email})" if sender.full_name else sender.email

    with override(language):
        role_label = str(RoleChoices(role).label).lower()
        context = {
            "title": gettext("%(name)s shared a form with you!") % {"name": sender_name},
            "message": gettext(
                '%(name)s invited you with the role "%(role)s" on the form: %(form)s'
            )
            % {"name": sender_label, "role": role_label, "form": form.title},
            "button_label": gettext("Open"),
            "brandname": settings.EMAIL_BRAND_NAME,
            "domain": settings.EMAIL_URL_APP or "",
            "link": f"{settings.EMAIL_URL_APP or ''}/forms/{form.id}/edit",
            "logo_img": settings.EMAIL_LOGO_IMG,
        }
        subject = gettext("%(name)s shared a form with you: %(form)s") % {
            "name": sender_name,
            "form": form.title,
        }
        send_mail(
            subject,
            render_to_string("mail/text/template.txt", context),
            settings.EMAIL_FROM,
            [email],
            html_message=render_to_string("mail/html/template.html", context),
            fail_silently=False,
        )
