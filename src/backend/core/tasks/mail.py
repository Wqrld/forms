"""Mail tasks: emails are always sent from a Celery worker, never in the request."""

import hashlib
import logging
import re
import smtplib
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.db.models import Q
from django.template import Context
from django.template.loader import get_template, render_to_string
from django.utils import timezone
from django.utils.translation import gettext, ngettext, override

from celery import shared_task
from lasuite.drf.models.choices import RoleChoices

from core import models, notifications

logger = logging.getLogger(__name__)


MAIL_TITLE_MAX_LENGTH = 60
# A scheme or `www.` link, or a bare `host.tld` (optionally with a path, or as an email address).
_LINK_RE = re.compile(
    r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)\S*"
    r"|(?:[\w.+-]+@)?\b[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,}\b(?:/\S*)?",
    re.IGNORECASE,
)


def clean_mail_title(title):
    """
    The title of a form as shown in an invitation: a stranger chooses it, so it has no link,
    stays on one line and is at most `MAIL_TITLE_MAX_LENGTH` characters.
    """
    text = " ".join(_LINK_RE.sub(" ", title or "").split())
    if len(text) > MAIL_TITLE_MAX_LENGTH:
        text = text[: MAIL_TITLE_MAX_LENGTH - 1].rstrip() + "…"
    return text or models.default_title()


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
    form_title = clean_mail_title(form.title)
    sender_name = sender.full_name or sender.email
    sender_label = f"{sender.full_name} ({sender.email})" if sender.full_name else sender.email

    with override(language):
        role_label = str(RoleChoices(role).label).lower()
        context = {
            "title": gettext("%(name)s shared a form with you!") % {"name": sender_name},
            "message": gettext(
                '%(name)s invited you with the role "%(role)s" on the form: %(form)s'
            )
            % {"name": sender_label, "role": role_label, "form": form_title},
            "button_label": gettext("Open"),
            "brandname": settings.EMAIL_BRAND_NAME,
            "domain": settings.EMAIL_URL_APP or "",
            "link": f"{settings.EMAIL_URL_APP or ''}/forms/{form.id}/edit",
            "logo_img": settings.EMAIL_LOGO_IMG,
        }
        subject = gettext("%(name)s shared a form with you: %(form)s") % {
            "name": sender_name,
            "form": form_title,
        }
        _send_templated_mail("template", subject, email, context)


def clean_subject(subject):
    """One line: a form title with a newline would be refused as a header injection."""
    return " ".join(str(subject).split())


def _send_templated_mail(template, subject, to, context, headers=None):
    """Send a mail made of the built `mail/{html,text}/<template>` pair."""
    subject = clean_subject(subject)
    # The text version is not HTML: its values must not be HTML-escaped.
    text = get_template(f"mail/text/{template}.txt").template.render(
        Context(context, autoescape=False)
    )
    message = EmailMultiAlternatives(
        subject,
        text,
        settings.EMAIL_FROM,
        [to],
        headers=headers,
    )
    message.attach_alternative(render_to_string(f"mail/html/{template}.html", context), "text/html")
    message.send(fail_silently=False)


def _base_context(form):
    """The context shared by the notification mails of a form."""
    domain = settings.EMAIL_URL_APP or ""
    return {
        "form_title": form.title,
        "brandname": settings.EMAIL_BRAND_NAME,
        "domain": domain,
        "logo_img": settings.EMAIL_LOGO_IMG,
        "link": f"{domain}/forms/{form.id}/responses",
    }


def _unsubscribe_context(subscription):
    """The unsubscribe link of the mail (a page of the app), and the one-click mail headers."""
    domain = settings.EMAIL_URL_APP or ""
    token = notifications.make_unsubscribe_token(subscription)
    api_url = f"{domain}/api/{settings.API_VERSION}/notifications/unsubscribe/?t={token}"
    return (
        {"unsubscribe_link": f"{domain}/notifications/unsubscribe?t={token}"},
        {
            "List-Unsubscribe": f"<{api_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        },
    )


def _subscribers(form):
    """The subscriptions of the active users who still may see the responses of the form."""
    subscriptions = models.NotificationSubscription.objects.filter(
        form=form, mode=models.NotificationModeChoices.EACH, user__is_active=True
    ).select_related("user")
    return [sub for sub in subscriptions if form.get_abilities(sub.user)["responses_list"]]


def _deliver(delivery, *mail_args):
    """
    Send the mail of a delivery once: nothing if it was already sent, else record the outcome.
    Return the error, if any, so that the caller goes on with the other recipients.
    """
    if delivery.status == models.EmailDeliveryStatusChoices.SENT:
        return None
    try:
        _send_templated_mail(*mail_args)
    except (smtplib.SMTPException, ConnectionError) as err:
        delivery.mark_failed(err)
        return err
    delivery.mark_sent()
    return None


def _raise_first(errors):
    """Make Celery retry the task (sent mails are skipped on the retry)."""
    if errors:
        raise errors[0]


@shared_task(ignore_result=True)
def notify_new_response(response_id):
    """
    Tell the subscribed collaborators about a new response: one mail per response, unless the
    form receives more than `NOTIFY_BURST_THRESHOLD` responses per window; the next ones are then
    counted and told in one summary mail per window.
    """
    window = settings.NOTIFY_BURST_WINDOW
    response = models.Response.objects.filter(pk=response_id).only("form_id").first()
    if response is None:  # deleted since the task was queued
        return

    counter_key = f"notify_burst:{response.form_id}"
    cache.add(counter_key, 0, window)
    if cache.incr(counter_key) <= settings.NOTIFY_BURST_THRESHOLD:
        send_response_notifications.delay(str(response_id))
        return

    suppressed_key = f"notify_suppressed:{response.form_id}"
    cache.add(suppressed_key, 0, window * 2)
    cache.incr(suppressed_key)
    if cache.add(f"notify_summary_lock:{response.form_id}", 1, window):
        send_response_summary.apply_async((str(response.form_id),), countdown=window)


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_response_notifications(response_id):
    """Mail the new response to each subscriber, in their language, at most once each."""
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    response = (
        models.Response.objects.select_related("form", "form_version")
        .filter(pk=response_id, form__hard_deleted_at__isnull=True)
        .first()
    )
    if response is None:
        return
    form = response.form

    errors = []
    for subscription in _subscribers(form):
        user = subscription.user
        delivery, _ = models.EmailDelivery.objects.get_or_create(
            kind=models.EmailDeliveryKindChoices.RESPONSE_NOTIFICATION,
            response=response,
            recipient=user.email,
            defaults={"form": form},
        )
        if delivery.status == models.EmailDeliveryStatusChoices.SENT:
            continue

        unsubscribe_context, headers = _unsubscribe_context(subscription)
        with override(user.language or settings.LANGUAGE_CODE):
            context = {**_base_context(form), **unsubscribe_context, "number": response.number}
            context["title"] = gettext("New response to “%(form)s”") % {"form": form.title}
            context["intro"] = gettext("%(form)s received a new response.") % {"form": form.title}
            context["button_label"] = gettext("View response")
            sender = response.respondent_email or gettext("Anonymous")
            context["meta"] = f"{notifications.format_date(response.submitted_at)} · {sender}"
            if subscription.include_answers:
                context["answers"], context["hidden_count"] = notifications.build_answer_rows(
                    response
                )
            subject = gettext("New response to “%(form)s” (#%(number)d)") % {
                "form": form.title,
                "number": response.number,
            }
            error = _deliver(
                delivery, "response_notification", subject, user.email, context, headers
            )
        if error:
            errors.append(error)
    _raise_first(errors)


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_response_summary(form_id):
    """End of a burst window: one mail telling how many responses came in, without answers."""
    lock_key = f"notify_summary_lock:{form_id}"
    suppressed_key = f"notify_suppressed:{form_id}"
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        cache.delete_many([lock_key, suppressed_key, f"notify_burst:{form_id}"])
        return

    form = models.Form.objects.filter(pk=form_id, hard_deleted_at__isnull=True).first()
    count = cache.get(suppressed_key) or 0
    # Released first: responses coming in from now on open the next window.
    cache.delete_many([lock_key, suppressed_key])
    if form is None or not count:
        return

    errors = []
    for subscription in _subscribers(form):
        user = subscription.user
        delivery = models.EmailDelivery.objects.create(
            kind=models.EmailDeliveryKindChoices.RESPONSE_SUMMARY,
            form=form,
            recipient=user.email,
        )
        unsubscribe_context, headers = _unsubscribe_context(subscription)
        with override(user.language or settings.LANGUAGE_CODE):
            subject = ngettext(
                "%(count)d new response to “%(form)s”",
                "%(count)d new responses to “%(form)s”",
                count,
            ) % {"count": count, "form": form.title}
            context = {
                **_base_context(form),
                **unsubscribe_context,
                "title": subject,
                "intro": ngettext(
                    "%(form)s received %(count)d new response.",
                    "%(form)s received %(count)d new responses.",
                    count,
                )
                % {"form": form.title, "count": count},
                "button_label": gettext("View responses"),
            }
            error = _deliver(delivery, "response_summary", subject, user.email, context, headers)
        if error:
            errors.append(error)
    # Retrying would resend to the recipients already told: only failures are worth a retry
    # and their summary row stays `failed`.
    if errors:
        logger.warning("Summary mail of the form %s failed: %s", form_id, errors[0])


DIGEST_FIRST_WINDOW = timedelta(hours=24)
# How many of the latest responses of a form a digest shows, and how many answers of each.
DIGEST_MAX_RESPONSES = 3
DIGEST_MAX_ANSWERS = 5


@shared_task(ignore_result=True)
def send_daily_digests():
    """
    Hourly beat: queue the digest of each user with a `daily_digest` subscription for whom it is
    now `NOTIFICATION_DIGEST_HOUR` in their own timezone (the server one when they have none).
    """
    default_zone = timezone.get_default_timezone()
    now = timezone.now()
    users = (
        models.User.objects.filter(
            is_active=True,
            notification_subscriptions__mode=models.NotificationModeChoices.DAILY_DIGEST,
            notification_subscriptions__form__hard_deleted_at__isnull=True,
        )
        .exclude(email="")
        .distinct()
    )
    for user in users:
        local_now = now.astimezone(user.timezone or default_zone)
        if local_now.hour == settings.NOTIFICATION_DIGEST_HOUR:
            send_user_digest.delay(str(user.pk), local_now.date().isoformat())


def _digest_subscriptions(user):
    """The digest subscriptions of a user to forms whose responses they still may see."""
    subscriptions = (
        models.NotificationSubscription.objects.filter(
            user=user,
            mode=models.NotificationModeChoices.DAILY_DIGEST,
            form__hard_deleted_at__isnull=True,
        )
        .select_related("form")
        .order_by("form__title", "form__created_at")
    )
    return [sub for sub in subscriptions if sub.form.get_abilities(user)["responses_list"]]


def _digest_form_context(subscription, now):
    """The block of a form in the digest, or None when it has no new response."""
    form = subscription.form
    new_responses = models.Response.objects.filter(
        form=form,
        submitted_at__gt=subscription.last_digest_at or now - DIGEST_FIRST_WINDOW,
        submitted_at__lte=now,
    )
    count = new_responses.count()
    if not count:
        return None

    rows = []
    if subscription.include_answers:
        for response in new_responses.select_related("form_version")[:DIGEST_MAX_RESPONSES]:
            sender = response.respondent_email or gettext("Anonymous")
            answers, _ = notifications.build_answer_rows(response, max_rows=DIGEST_MAX_ANSWERS)
            rows.append(
                {
                    "meta": f"#{response.number} · "
                    f"{notifications.format_date(response.submitted_at)} · {sender}",
                    "answers": answers,
                }
            )
    unsubscribe_context, headers = _unsubscribe_context(subscription)
    return {
        "count": count,
        "headers": headers,
        "context": {
            "title": form.title,
            "summary": ngettext("%(count)d new response", "%(count)d new responses", count)
            % {"count": count},
            "link": _base_context(form)["link"],
            "unsubscribe_link": unsubscribe_context["unsubscribe_link"],
            "responses": rows,
        },
    }


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_user_digest(user_id, digest_date):
    """
    Mail a user the responses received since their previous digest, all their digest forms in
    one mail, at most once per local day (`digest_date`). The window of each subscription only
    advances once the mail left, so a failed mail is retried with the same responses.
    """
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    user = models.User.objects.filter(pk=user_id, is_active=True).first()
    if user is None or not user.email:
        return
    now = timezone.now()
    delivery_key = {
        "kind": models.EmailDeliveryKindChoices.RESPONSE_DIGEST,
        "digest_date": digest_date,
        "recipient": user.email,
    }

    sent = models.EmailDelivery.objects.filter(
        **delivery_key, status=models.EmailDeliveryStatusChoices.SENT
    ).first()
    if sent is not None:  # a retry of a task that died after sending: only close the window
        models.NotificationSubscription.objects.filter(
            Q(last_digest_at__isnull=True) | Q(last_digest_at__lt=sent.sent_at),
            user=user,
            mode=models.NotificationModeChoices.DAILY_DIGEST,
        ).update(last_digest_at=sent.sent_at)
        return

    with override(user.language or settings.LANGUAGE_CODE), timezone.override(user.timezone):
        blocks = []
        for subscription in _digest_subscriptions(user):
            block = _digest_form_context(subscription, now)
            if block:
                blocks.append((subscription, block))
        if not blocks:
            return

        total = sum(block["count"] for _, block in blocks)
        subject = ngettext(
            "Forms daily digest: %(count)d new response",
            "Forms daily digest: %(count)d new responses",
            total,
        ) % {"count": total}
        context = {
            "title": subject,
            "brandname": settings.EMAIL_BRAND_NAME,
            "domain": settings.EMAIL_URL_APP or "",
            "logo_img": settings.EMAIL_LOGO_IMG,
            "forms": [block["context"] for _, block in blocks],
        }
        delivery, _ = models.EmailDelivery.objects.get_or_create(**delivery_key)
        # The unsubscribe header can only name one subscription: the first form's.
        error = _deliver(
            delivery, "response_digest", subject, user.email, context, blocks[0][1]["headers"]
        )
    if error:
        raise error
    models.NotificationSubscription.objects.filter(
        pk__in=[subscription.pk for subscription, _ in blocks]
    ).update(last_digest_at=now)


RECEIPT_RATE_WINDOW = 60 * 60
RECEIPT_MAX_ANSWER_LENGTH = 2000


def _receipt_recipient(response):
    """
    Where the copy of a response goes, or None. The signed-in respondent gets it at the email of
    their account. A typed address is only trusted in `any` mode, never on a public form.
    """
    if response.respondent_id and response.respondent.is_active and response.respondent.email:
        return response.respondent.email
    if (
        settings.FORMS_RESPONDENT_RECEIPT_MODE == "any"
        and response.respondent_email
        and response.form.response_reach != models.LinkReachChoices.PUBLIC
    ):
        return response.respondent_email
    return None


def _receipt_rate_allows(response, recipient):
    """Count a typed-address receipt against the per recipient and per form hourly limits."""
    digest = hashlib.sha256(recipient.lower().encode()).hexdigest()
    for key, limit in (
        (f"receipt_rate:to:{digest}", settings.FORMS_RECEIPT_RATE_PER_RECIPIENT),
        (f"receipt_rate:form:{response.form_id}", settings.FORMS_RECEIPT_RATE_PER_FORM),
    ):
        cache.add(key, 0, RECEIPT_RATE_WINDOW)
        if cache.incr(key) > limit:
            return False
    return True


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_respondent_receipt(response_id):
    """Mail the respondent a copy of their answers, at most once per response."""
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    response = (
        models.Response.objects.select_related("form", "form_version", "respondent")
        .filter(pk=response_id, form__hard_deleted_at__isnull=True)
        .first()
    )
    if response is None:
        return
    recipient = _receipt_recipient(response)
    if recipient is None:
        return

    delivery, created = models.EmailDelivery.objects.get_or_create(
        kind=models.EmailDeliveryKindChoices.RESPONDENT_RECEIPT,
        response=response,
        recipient=recipient,
        defaults={"form": response.form},
    )
    if delivery.status == models.EmailDeliveryStatusChoices.SENT:
        return
    typed = not response.respondent_id
    if created and typed and not _receipt_rate_allows(response, recipient):
        delivery.mark_failed("rate limited")
        return

    form = response.form
    language = (response.respondent and response.respondent.language) or settings.LANGUAGE_CODE
    with override(language):
        rows, _ = notifications.build_answer_rows(
            response, max_rows=len(response.answers), max_length=RECEIPT_MAX_ANSWER_LENGTH
        )
        subject = gettext("Copy of your answers to “%(form)s”") % {"form": form.title}
        context = {
            **_base_context(form),
            "title": subject,
            "intro": gettext("Thank you! Here is a copy of your answers to “%(form)s”.")
            % {"form": form.title},
            "meta": notifications.format_date(response.submitted_at),
            "answers": rows,
            "privacy_notice": response.form_version.schema["settings"].get("privacy_notice", ""),
        }
        error = _deliver(delivery, "respondent_receipt", subject, recipient, context)
    if error:
        raise error


def _drive_failure_message(code, count):
    """Why the spreadsheet stopped, and what fixes it (translated in the caller's language)."""
    if code == "drive_connection_revoked":
        return ngettext(
            "Forms can no longer write to your Drive, so your responses spreadsheet is no "
            "longer updated. Connect Drive again from the responses page to resume it.",
            "Forms can no longer write to your Drive, so %(count)d responses spreadsheets are "
            "no longer updated. Connect Drive again from the responses page to resume them.",
            count,
        ) % {"count": count}
    if code == "drive_file_not_found":
        return gettext(
            "The responses spreadsheet was deleted from Drive, or you lost access to it. "
            "Create a new spreadsheet from the responses page."
        )
    if code == "drive_file_too_large":
        return gettext(
            "The responses spreadsheet is now larger than Drive accepts and is no longer "
            "updated. Download the responses from the responses page instead."
        )
    return gettext(
        "The responses spreadsheet could not be updated several times in a row, so its "
        'updates are paused. Use "Sync now" on the responses page to try again.'
    )


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_drive_sync_failed(user_id, form_id, code, count=1):
    """Tell the owner of a Drive spreadsheet link that its sync stopped and how to fix it."""
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    user = models.User.objects.filter(pk=user_id, is_active=True).first()
    form = models.Form.objects.filter(pk=form_id, hard_deleted_at__isnull=True).first()
    if user is None or form is None or not user.email:
        return

    with override(user.language or settings.LANGUAGE_CODE):
        context = _base_context(form)
        title = gettext("Your responses spreadsheet is no longer updated")
        context.update(
            {
                "title": title,
                "message": _drive_failure_message(code, count),
                "button_label": gettext("Open the responses"),
            }
        )
        subject = gettext("%(form)s: the responses spreadsheet is no longer updated") % {
            "form": form.title
        }
        _send_templated_mail("template", subject, user.email, context)


@shared_task(
    autoretry_for=(smtplib.SMTPException, ConnectionError),
    max_retries=5,
    retry_backoff=True,
    ignore_result=True,
)
def send_export_ready(export_id):
    """Tell the requester of an export that its file can be downloaded, at most once."""
    if not settings.EMAIL_HOST:
        logger.debug("EMAIL_HOST host is not set, skipping email sending")
        return

    export = (
        models.Export.objects.select_related("form", "requested_by")
        .filter(
            pk=export_id,
            status=models.ExportStatusChoices.DONE,
            form__hard_deleted_at__isnull=True,
            requested_by__is_active=True,
        )
        .first()
    )
    if export is None or not export.requested_by.email:
        return
    user, form = export.requested_by, export.form

    delivery, _ = models.EmailDelivery.objects.get_or_create(
        kind=models.EmailDeliveryKindChoices.EXPORT_READY,
        export=export,
        recipient=user.email,
        defaults={"form": form},
    )
    if delivery.status == models.EmailDeliveryStatusChoices.SENT:
        return

    domain = settings.EMAIL_URL_APP or ""
    with override(user.language or settings.LANGUAGE_CODE):
        subject = gettext("Your export of “%(form)s” is ready") % {"form": form.title}
        context = {
            **_base_context(form),
            "title": subject,
            "intro": gettext("The export of the responses to “%(form)s” is ready.")
            % {"form": form.title},
            "meta": ngettext(
                "%(count)d response · %(format)s file · available until %(expiry)s",
                "%(count)d responses · %(format)s file · available until %(expiry)s",
                export.response_count,
            )
            % {
                "count": export.response_count,
                "format": export.format.upper(),
                "expiry": notifications.format_date(export.expires_at),
            },
            "button_label": gettext("Download"),
            "link": f"{domain}/api/{settings.API_VERSION}/forms/{form.id}/exports/{export.id}/"
            "download/",
        }
        error = _deliver(delivery, "export_ready", subject, user.email, context)
    if error:
        raise error
