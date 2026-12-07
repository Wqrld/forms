"""Test the response notification tasks."""

import smtplib
from datetime import UTC, datetime
from unittest import mock

from django.core import mail
from django.core.cache import cache

import pytest
from celery.exceptions import Retry

from core import factories, models, notifications
from core.tasks import notify_new_response, send_response_notifications, send_response_summary

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def mail_settings(settings):
    """Mails are sent (to the locmem backend) with known links."""
    settings.EMAIL_HOST = "mailcatcher"
    settings.EMAIL_URL_APP = "https://forms.example.org"
    settings.EMAIL_BRAND_NAME = "Forms"
    settings.EMAIL_LOGO_IMG = "https://forms.example.org/logo.png"
    settings.LANGUAGE_CODE = "en-us"


def make_response(form=None, **kwargs):
    """A response with a long text, a choice and a scale answer to a published form."""
    form = form or factories.FormFactory(title="Poll")
    name = factories.QuestionFactory(form=form, title="Name", required=True)
    scale = factories.QuestionFactory(
        form=form, type="linear_scale", title="Mood", config={"min": 1, "max": 5}
    )
    form.publish(form.creator)
    answers = kwargs.pop("answers", {str(name.id): "Ann <b>", str(scale.id): 4})
    return factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        answers=answers,
        respondent_email=kwargs.pop("respondent_email", "ann@example.org"),
        **kwargs,
    )


def subscribe(form, role="reader", **kwargs):
    """A user with a role on the form and a subscription."""
    user = factories.UserFactory(language="en-us")
    factories.FormAccessFactory(form=form, user=user, role=role)
    return factories.NotificationSubscriptionFactory(form=form, user=user, **kwargs)


def test_tasks_notify_new_response_sends_one_mail_per_subscriber():
    """Subscribers with `each` get a mail with the answers, the others none."""
    response = make_response()
    sub = subscribe(response.form)
    subscribe(response.form, mode="off")
    factories.NotificationSubscriptionFactory(form=response.form, mode="each")  # no access

    notify_new_response(str(response.id))

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [sub.user.email]
    assert message.subject == f"New response to “Poll” (#{response.number})"
    text, html = message.body, message.alternatives[0][0]
    assert "ann@example.org" in text
    assert "Name" in text and "Ann <b>" in text  # not HTML-escaped in the text version
    assert "Ann &lt;b&gt;" in html and "Ann <b>" not in html
    assert "Mood" in text and "4" in text
    assert f"https://forms.example.org/forms/{response.form.id}/responses" in html
    assert "https://forms.example.org/notifications/unsubscribe?t=" in text
    delivery = models.EmailDelivery.objects.get()
    assert (delivery.status, delivery.recipient, delivery.response) == (
        "sent",
        sub.user.email,
        response,
    )
    assert delivery.sent_at


def test_tasks_notify_new_response_unsubscribe_headers():
    """The mail carries the one-click unsubscribe headers pointing at the API."""
    response = make_response()
    sub = subscribe(response.form)

    notify_new_response(str(response.id))

    headers = mail.outbox[0].extra_headers
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    link = headers["List-Unsubscribe"].strip("<>")
    assert link.startswith("https://forms.example.org/api/v1.0/notifications/unsubscribe/?t=")
    token = link.split("?t=")[1]
    assert notifications.read_unsubscribe_token(token) == str(sub.pk)


def test_tasks_notify_new_response_anonymous_respondent():
    """Without a respondent email the mail says "Anonymous"."""
    response = make_response(respondent_email=None)
    subscribe(response.form)

    notify_new_response(str(response.id))

    assert "Anonymous" in mail.outbox[0].body


def test_tasks_notify_new_response_idempotent():
    """Running the task twice sends one mail."""
    response = make_response()
    subscribe(response.form)

    notify_new_response(str(response.id))
    send_response_notifications(str(response.id))

    assert len(mail.outbox) == 1
    assert models.EmailDelivery.objects.count() == 1


def test_tasks_notify_new_response_lost_access():
    """A subscriber who lost access, or was deactivated, gets nothing."""
    response = make_response()
    lost = subscribe(response.form)
    models.FormAccess.objects.filter(user=lost.user).delete()
    inactive = subscribe(response.form)
    inactive.user.is_active = False
    inactive.user.save()

    notify_new_response(str(response.id))

    assert not mail.outbox
    assert not models.EmailDelivery.objects.exists()


def test_tasks_notify_new_response_without_answers():
    """`include_answers` off: only the header and the button."""
    response = make_response()
    subscribe(response.form, include_answers=False)

    notify_new_response(str(response.id))

    body = mail.outbox[0].body + mail.outbox[0].alternatives[0][0]
    assert "Ann" not in body and "Mood" not in body
    assert "ann@example.org" in body


def test_tasks_notify_new_response_language():
    """Each recipient reads the mail in their own language (here, the date format)."""
    submitted_at = datetime(2026, 3, 5, 12, 0, tzinfo=UTC)
    response = make_response(submitted_at=submitted_at)
    french = subscribe(response.form)
    french.user.language = "fr-fr"
    french.user.save()
    english = subscribe(response.form)

    notify_new_response(str(response.id))

    bodies = {m.to[0]: m.body for m in mail.outbox}
    assert "5 mars 2026" in bodies[french.user.email]
    assert "March 5, 2026" in bodies[english.user.email]


def test_tasks_notify_new_response_truncates_and_limits_answers():
    """Long answers are cut, and only the first pairs are listed."""
    form = factories.FormFactory(title="Poll")
    questions = [
        factories.QuestionFactory(form=form, type="long_text", title=f"Question {i}")
        for i in range(notifications.MAX_ANSWERS + 3)
    ]
    form.publish(form.creator)
    response = factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        answers={str(q.id): "x" * 500 for q in questions},
    )
    subscribe(form)

    notify_new_response(str(response.id))

    body = mail.outbox[0].body
    assert "x" * 299 + "…" in body and "x" * 300 not in body
    assert f"Question {notifications.MAX_ANSWERS - 1}" in body
    assert f"Question {notifications.MAX_ANSWERS}" not in body
    assert "3 more answers" in body


def test_tasks_notify_new_response_retries_on_smtp_error():
    """A failing recipient is recorded and retried; the sent ones are not sent twice."""
    response = make_response()
    first, second = subscribe(response.form), subscribe(response.form)
    real_send = mail.EmailMultiAlternatives.send

    def flaky(message, *args, **kwargs):
        if message.to == [second.user.email] and flaky.fail:
            raise smtplib.SMTPException("down")
        return real_send(message, *args, **kwargs)

    flaky.fail = True
    with mock.patch.object(mail.EmailMultiAlternatives, "send", flaky):
        with pytest.raises(Retry):
            send_response_notifications.apply(args=(str(response.id),), throw=True).get()
        assert [m.to for m in mail.outbox] == [[first.user.email]]
        failed = models.EmailDelivery.objects.get(recipient=second.user.email)
        assert (failed.status, failed.error) == ("failed", "down")

        flaky.fail = False
        send_response_notifications(str(response.id))

    assert sorted(m.to[0] for m in mail.outbox) == sorted([first.user.email, second.user.email])
    assert set(models.EmailDelivery.objects.values_list("status", flat=True)) == {"sent"}


def test_tasks_notify_new_response_no_smtp_host(settings):
    """Without a mail host nothing is sent nor recorded."""
    settings.EMAIL_HOST = None
    response = make_response()
    subscribe(response.form)

    notify_new_response(str(response.id))

    assert not mail.outbox
    assert not models.EmailDelivery.objects.exists()


def test_tasks_notify_new_response_burst(settings):
    """Past the threshold the mails stop; one summary is scheduled, then sent with the count."""
    settings.NOTIFY_BURST_THRESHOLD = 2
    form = factories.FormFactory(title="Poll")
    sub = subscribe(form)
    responses = [make_response(form) for _ in range(1)]
    responses += [
        factories.ResponseFactory(form=form, form_version=form.current_version) for _ in range(4)
    ]

    with mock.patch("core.tasks.mail.send_response_summary.apply_async") as schedule:
        for response in responses:
            notify_new_response(str(response.id))

    assert len(mail.outbox) == 2  # the first two only
    schedule.assert_called_once_with((str(form.id),), countdown=settings.NOTIFY_BURST_WINDOW)

    send_response_summary(str(form.id))

    assert len(mail.outbox) == 3
    summary = mail.outbox[2]
    assert summary.to == [sub.user.email]
    assert summary.subject == "3 new responses to “Poll”"
    assert "Ann" not in summary.body
    assert models.EmailDelivery.objects.filter(kind="response_summary").count() == 1

    # The window is over: the next burst response opens a new one, an empty one sends nothing.
    send_response_summary(str(form.id))
    assert len(mail.outbox) == 3
    with mock.patch("core.tasks.mail.send_response_summary.apply_async") as schedule:
        notify_new_response(str(responses[-1].id))
    schedule.assert_called_once()
    assert cache.get(f"notify_suppressed:{form.id}") == 1
