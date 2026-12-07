"""Test the copy of their answers that respondents can get."""
# pylint: disable=no-member

from django.core import mail

import pytest

from core import factories, models
from core.tasks import send_respondent_receipt

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def mail_settings(settings):
    """Mails are sent to the locmem backend."""
    settings.EMAIL_HOST = "mailcatcher"
    settings.EMAIL_URL_APP = "https://forms.example.org"
    settings.LANGUAGE_CODE = "en-us"


def make_response(reach="authenticated", user=None, typed=None, privacy="", title="Poll"):
    """A response with one answer to a published form."""
    form = factories.FormFactory(title=title, response_reach=reach)
    form.settings.privacy_notice = privacy
    form.save()
    question = factories.QuestionFactory(form=form, title="Name <i>", required=True)
    form.publish(form.creator)
    return factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        answers={str(question.id): "Ann <b>x</b>"},
        respondent=user,
        respondent_email=typed,
    )


@pytest.mark.parametrize("reach", ["public", "authenticated", "restricted"])
def test_tasks_respondent_receipt_verified_only_signed_in(reach):
    """In `verified_only` mode (default), the signed-in respondent gets it at their own email."""
    user = factories.UserFactory(language="en-us")
    response = make_response(reach, user=user, typed="typed@example.org")

    send_respondent_receipt(str(response.id))

    assert [m.to for m in mail.outbox] == [[user.email]]
    message = mail.outbox[0]
    assert message.subject == "Copy of your answers to “Poll”"
    assert "You received this because you asked for a copy" in message.body
    assert "unsubscribe" not in message.body.lower()
    assert models.EmailDelivery.objects.get().kind == "respondent_receipt"


@pytest.mark.parametrize("reach", ["public", "authenticated", "restricted"])
def test_tasks_respondent_receipt_verified_only_never_typed(reach):
    """Typed addresses get nothing in `verified_only` mode."""
    response = make_response(reach, typed="typed@example.org")

    send_respondent_receipt(str(response.id))

    assert not mail.outbox
    assert not models.EmailDelivery.objects.exists()


@pytest.mark.parametrize(
    ("reach", "sent"), [("public", False), ("authenticated", True), ("restricted", True)]
)
def test_tasks_respondent_receipt_any_typed(settings, reach, sent):
    """In `any` mode typed addresses get it, except on public forms (no captcha yet)."""
    settings.FORMS_RESPONDENT_RECEIPT_MODE = "any"
    response = make_response(reach, typed="typed@example.org")

    send_respondent_receipt(str(response.id))

    assert [m.to for m in mail.outbox] == ([["typed@example.org"]] if sent else [])


def test_tasks_respondent_receipt_any_anonymous_without_email(settings):
    """Nobody to write to: nothing is sent."""
    settings.FORMS_RESPONDENT_RECEIPT_MODE = "any"
    response = make_response("authenticated")

    send_respondent_receipt(str(response.id))

    assert not mail.outbox


def test_tasks_respondent_receipt_idempotent():
    """Running the task twice sends one mail."""
    user = factories.UserFactory()
    response = make_response(user=user)

    send_respondent_receipt(str(response.id))
    send_respondent_receipt(str(response.id))

    assert len(mail.outbox) == 1
    assert models.EmailDelivery.objects.count() == 1


def test_tasks_respondent_receipt_rate_limit_per_recipient(settings):
    """A typed address gets 3 copies an hour, whatever the form."""
    settings.FORMS_RESPONDENT_RECEIPT_MODE = "any"
    responses = [make_response(typed="victim@example.org") for _ in range(4)]

    for response in responses:
        send_respondent_receipt(str(response.id))

    assert len(mail.outbox) == 3
    assert models.EmailDelivery.objects.filter(status="failed").count() == 1


def test_tasks_respondent_receipt_rate_limit_per_form(settings):
    """A form sends at most 100 copies an hour (lowered here)."""
    settings.FORMS_RESPONDENT_RECEIPT_MODE = "any"
    settings.FORMS_RECEIPT_RATE_PER_FORM = 2
    first = make_response(typed="a@example.org")
    others = [
        factories.ResponseFactory(
            form=first.form,
            form_version=first.form_version,
            respondent_email=f"{n}@example.org",
        )
        for n in range(3)
    ]

    for response in others:
        send_respondent_receipt(str(response.id))

    assert len(mail.outbox) == 2


def test_tasks_respondent_receipt_rate_limit_not_for_signed_in(settings):
    """The limits protect typed addresses: signed-in respondents are not counted."""
    settings.FORMS_RECEIPT_RATE_PER_RECIPIENT = 1
    user = factories.UserFactory()
    for _ in range(3):
        send_respondent_receipt(str(make_response(user=user).id))

    assert len(mail.outbox) == 3


def test_tasks_respondent_receipt_escapes_author_content():
    """Titles, answers and the privacy notice are plain text: HTML is escaped."""
    user = factories.UserFactory()
    response = make_response(user=user, privacy="Read <script>alert(1)</script>", title="<b>Poll")

    send_respondent_receipt(str(response.id))

    html = mail.outbox[0].alternatives[0][0]
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "Ann <b>x</b>" not in html and "Ann &lt;b&gt;x&lt;/b&gt;" in html
    assert "Name &lt;i&gt;" in html
    assert "Name <i>" in mail.outbox[0].body  # text version stays text
    assert "Read <script>alert(1)</script>" in mail.outbox[0].body


def test_tasks_respondent_receipt_no_smtp_host(settings):
    """Without a mail host nothing is sent."""
    settings.EMAIL_HOST = None
    response = make_response(user=factories.UserFactory())

    send_respondent_receipt(str(response.id))

    assert not mail.outbox
