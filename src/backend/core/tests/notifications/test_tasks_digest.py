"""Test the daily digest of new responses."""

import smtplib
from datetime import UTC, datetime, timedelta
from unittest import mock

from django.core import mail

import pytest
from freezegun import freeze_time

from core import factories, models
from core.tasks import send_daily_digests, send_user_digest

pytestmark = pytest.mark.django_db

NOON = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
EIGHT = datetime(2026, 12, 11, 8, 5, tzinfo=UTC)


@pytest.fixture(autouse=True)
def mail_settings(settings):
    """Mails are sent (to the locmem backend) with known links, digest at 8:00."""
    settings.EMAIL_HOST = "mailcatcher"
    settings.EMAIL_URL_APP = "https://forms.example.org"
    settings.EMAIL_BRAND_NAME = "Forms"
    settings.EMAIL_LOGO_IMG = "https://forms.example.org/logo.png"
    settings.LANGUAGE_CODE = "en-us"
    settings.NOTIFICATION_DIGEST_HOUR = 8


def make_form(title="Poll"):
    """A published form with a required text question."""
    form = factories.FormFactory(title=title)
    question = factories.QuestionFactory(form=form, title="Name", required=True)
    form.publish(form.creator)
    return form, question


def respond(form, question, text="Ann", at=NOON, **kwargs):
    """A response submitted at `at`."""
    return factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        answers={str(question.id): text},
        submitted_at=at,
        respondent_email=kwargs.pop("respondent_email", "ann@example.org"),
        **kwargs,
    )


def digest_user(form, user=None, role="reader", **kwargs):
    """A user with a role on the form and a daily digest subscription."""
    user = user or factories.UserFactory(language="en-us")
    factories.FormAccessFactory(form=form, user=user, role=role)
    return factories.NotificationSubscriptionFactory(
        form=form, user=user, mode="daily_digest", **kwargs
    )


def test_tasks_digest_beat_selects_users_in_their_digest_hour():
    """Only the users whose local time is in the digest hour are queued."""
    paris = factories.UserFactory(timezone="Europe/Paris")  # 8:05 UTC is 9:05 there
    utc = factories.UserFactory(timezone="UTC")
    tokyo = factories.UserFactory(timezone="Asia/Tokyo")  # 17:05
    for user in (paris, utc, tokyo):
        digest_user(make_form()[0], user)

    with freeze_time(EIGHT), mock.patch("core.tasks.mail.send_user_digest.delay") as delay:
        send_daily_digests()
    assert [call.args for call in delay.call_args_list] == [(str(utc.pk), "2026-12-11")]

    with (
        freeze_time(EIGHT - timedelta(hours=1)),
        mock.patch("core.tasks.mail.send_user_digest.delay") as delay,
    ):
        send_daily_digests()
    assert [call.args for call in delay.call_args_list] == [(str(paris.pk), "2026-12-11")]

    with (
        freeze_time(datetime(2026, 12, 10, 23, 0, tzinfo=UTC)),
        mock.patch("core.tasks.mail.send_user_digest.delay") as delay,
    ):  # 8:00 on the 11th in Tokyo
        send_daily_digests()
    assert [call.args for call in delay.call_args_list] == [(str(tokyo.pk), "2026-12-11")]


def test_tasks_digest_beat_ignores_other_modes_and_inactive_users():
    """Users without a digest subscription, or inactive, are not queued."""
    form, _ = make_form()
    factories.NotificationSubscriptionFactory(form=form, mode="each")
    digest_user(form, factories.UserFactory(is_active=False))
    digest_user(make_form()[0], factories.UserFactory(), role="reader")

    with freeze_time(EIGHT), mock.patch("core.tasks.mail.send_user_digest.delay") as delay:
        send_daily_digests()
    assert delay.call_count == 1


def test_tasks_digest_beat_runs_the_whole_flow():
    """The beat task sends the mail through the eager Celery."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)

    with freeze_time(EIGHT):
        send_daily_digests()

    assert [m.to for m in mail.outbox] == [[sub.user.email]]


def test_tasks_digest_groups_the_forms_in_one_mail():
    """One mail per user, with each form's count, link and latest answers."""
    form_a, question_a = make_form("Alpha")
    form_b, question_b = make_form("Beta")
    sub = digest_user(form_a)
    digest_user(form_b, sub.user)
    for i in range(5):
        respond(form_a, question_a, text=f"answer {i}", at=NOON + timedelta(minutes=i))
    respond(form_b, question_b, text="Bea <b>")
    respond(form_a, question_a, text="too old", at=NOON - timedelta(days=2))

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.subject == "Forms daily digest: 6 new responses"
    text, html = message.body, message.alternatives[0][0]
    assert "Alpha" in text and "Beta" in text
    assert "5 new responses" in text and "1 new response" in text
    assert "answer 4" in text and "answer 2" in text  # the latest three
    assert "answer 1" not in text and "too old" not in text
    assert "Bea <b>" in text and "Bea &lt;b&gt;" in html
    assert f"https://forms.example.org/forms/{form_a.id}/responses" in html
    assert f"https://forms.example.org/forms/{form_b.id}/responses" in html
    assert text.count("https://forms.example.org/notifications/unsubscribe?t=") == 2
    assert message.extra_headers["List-Unsubscribe"].startswith("<https://forms.example.org/api/")
    assert message.extra_headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    delivery = models.EmailDelivery.objects.get()
    assert (delivery.kind, delivery.status, delivery.form) == ("response_digest", "sent", None)
    assert delivery.digest_date.isoformat() == "2026-12-11"
    for subscription in models.NotificationSubscription.objects.all():
        assert subscription.last_digest_at == EIGHT


def test_tasks_digest_without_answers():
    """`include_answers` off: counts and links only."""
    form, question = make_form()
    sub = digest_user(form, include_answers=False)
    respond(form, question, text="secret")

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert "1 new response" in mail.outbox[0].body
    assert "secret" not in mail.outbox[0].body


def test_tasks_digest_nothing_without_new_responses():
    """No response in the window: no mail, no delivery, the window does not move."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question, at=NOON - timedelta(days=3))

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert not mail.outbox
    assert not models.EmailDelivery.objects.exists()
    sub.refresh_from_db()
    assert sub.last_digest_at is None


def test_tasks_digest_covers_the_responses_since_the_previous_digest():
    """The window starts at `last_digest_at`; a response is told once."""
    form, question = make_form()
    sub = digest_user(form, last_digest_at=NOON)
    respond(form, question, text="before", at=NOON - timedelta(hours=1))
    respond(form, question, text="after", at=NOON + timedelta(hours=1))

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")
    assert "after" in mail.outbox[0].body and "before" not in mail.outbox[0].body

    with freeze_time(EIGHT + timedelta(days=1)):
        send_user_digest(str(sub.user.pk), "2026-12-12")
    assert len(mail.outbox) == 1


@pytest.mark.parametrize("case", ["lost_access", "inactive", "deleted", "off"])
def test_tasks_digest_excludes(case):
    """No digest for who lost access, inactive users, deleted forms and other modes."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)
    if case == "lost_access":
        models.FormAccess.objects.filter(form=form, user=sub.user).delete()
    elif case == "inactive":
        sub.user.is_active = False
        sub.user.save()
    elif case == "deleted":
        form.soft_delete()
    else:
        sub.mode = "off"
        sub.save()

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert not mail.outbox


def test_tasks_digest_hard_deleted_form_is_left_out():
    """A form removed from the trash does not appear; the other forms still do."""
    form, question = make_form()
    gone, gone_question = make_form("Gone")
    sub = digest_user(form)
    digest_user(gone, sub.user)
    respond(form, question)
    respond(gone, gone_question)
    models.Form.objects.filter(pk=gone.pk).update(hard_deleted_at=NOON)

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert "Gone" not in mail.outbox[0].body


def test_tasks_digest_is_idempotent_for_a_day():
    """A second run of the same day sends nothing and closes the window."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")
        # A later response, and the task replayed (retry, duplicate beat run).
        respond(form, question, text="later", at=EIGHT + timedelta(minutes=1))
        with freeze_time(EIGHT + timedelta(minutes=2)):
            send_user_digest(str(sub.user.pk), "2026-12-11")

    assert len(mail.outbox) == 1
    assert models.EmailDelivery.objects.count() == 1


def test_tasks_digest_closes_the_window_of_a_mail_sent_before_a_crash():
    """The delivery is sent but the window did not advance: the replay only advances it."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)
    models.EmailDelivery.objects.create(
        kind="response_digest",
        digest_date="2026-12-11",
        recipient=sub.user.email,
        status="sent",
        sent_at=EIGHT,
    )

    with freeze_time(EIGHT + timedelta(minutes=5)):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert not mail.outbox
    sub.refresh_from_db()
    assert sub.last_digest_at == EIGHT


def test_tasks_digest_keeps_the_window_when_sending_fails():
    """A failed send leaves `last_digest_at`; the retry sends the same responses once."""
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)

    with freeze_time(EIGHT):
        with (
            mock.patch(
                "core.tasks.mail._send_templated_mail", side_effect=smtplib.SMTPException("down")
            ),
            pytest.raises(smtplib.SMTPException),
        ):
            send_user_digest.run(str(sub.user.pk), "2026-12-11")
        sub.refresh_from_db()
        assert sub.last_digest_at is None
        assert models.EmailDelivery.objects.get().status == "failed"

        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert len(mail.outbox) == 1
    sub.refresh_from_db()
    assert sub.last_digest_at == EIGHT
    assert models.EmailDelivery.objects.get().status == "sent"


def test_tasks_digest_in_the_language_of_the_user():
    """The subject and body follow the language of the user."""
    form, question = make_form()
    sub = digest_user(form)
    sub.user.language = "fr-fr"
    sub.user.save()
    respond(form, question)

    with freeze_time(EIGHT):
        send_user_digest(str(sub.user.pk), "2026-12-11")

    assert mail.outbox[0].subject == "Résumé quotidien de Forms : 1 nouvelle réponse"
    assert "1 nouvelle réponse" in mail.outbox[0].body


def test_tasks_digest_skipped_without_mail_host(settings):
    """Without EMAIL_HOST nothing is sent."""
    settings.EMAIL_HOST = None
    form, question = make_form()
    sub = digest_user(form)
    respond(form, question)

    send_user_digest(str(sub.user.pk), "2026-12-11")

    assert not mail.outbox
