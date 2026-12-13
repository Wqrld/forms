"""Test the hardening of the review of doc 08: mail subjects, field limits, Sentry, throttles."""
# pylint: disable=no-member

from unittest import mock

from django.core import mail
from django.test import override_settings

import pytest
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.tasks import notify_new_response, send_invitation_email, send_respondent_receipt
from core.tasks.mail import clean_subject

from forms_project.sentry import scrub_event
from forms_project.settings import Base, Production

pytestmark = pytest.mark.django_db


def owner_client(form):
    """A client of an owner of the form."""
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)
    return client


# Mail subjects


@pytest.fixture(name="mail_settings")
def mail_settings_fixture(settings):
    """Mails are sent to the locmem backend."""
    settings.EMAIL_HOST = "mailcatcher"
    settings.EMAIL_URL_APP = "https://forms.example.org"
    settings.LANGUAGE_CODE = "en-us"


def test_clean_subject_collapses_whitespace():
    """Newlines, tabs and runs of spaces become single spaces."""
    assert clean_subject("a\nb\r\nc\t d   e ") == "a b c d e"


@pytest.mark.usefixtures("mail_settings")
def test_tasks_mail_subjects_with_newline_in_title():
    """A title with a line break does not make the mails fail."""
    form = factories.FormFactory(title="Evil\r\nBcc: x@example.org", response_reach="authenticated")
    question = factories.QuestionFactory(form=form, title="Name", required=True)
    form.publish(form.creator)
    user = factories.UserFactory(language="en-us")
    response = factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        answers={str(question.id): "Ann"},
        respondent=user,
    )
    factories.FormAccessFactory(form=form, user=form.creator, role="owner")
    factories.NotificationSubscriptionFactory(form=form, user=form.creator, mode="each")

    notify_new_response(str(response.id))
    send_respondent_receipt(str(response.id))
    send_invitation_email(str(form.id), "a@example.org", "reader", str(form.creator.id), "en-us")

    assert len(mail.outbox) == 3
    for message in mail.outbox:
        assert "\n" not in message.subject
        # The invitation shows a cleaned title, without the address.
        assert "Evil Bcc:" in message.subject
        assert not message.extra_headers.get("Bcc")


# Length limits


def test_api_forms_update_settings_texts_are_limited():
    """Settings texts accept 5000 characters, not more."""
    form = factories.FormFactory()
    client = owner_client(form)

    def patch(**settings):
        return client.patch(
            f"/api/v1.0/forms/{form.id}/",
            {"settings": settings},
            format="json",
            HTTP_IF_MATCH=str(models.Form.objects.get(pk=form.pk).draft_revision),
        )

    assert patch(confirmation_message="x" * 5000).status_code == 200
    for field in ("confirmation_message", "closed_message", "privacy_notice"):
        assert patch(**{field: "x" * 5001}).status_code == 400


def test_api_questions_create_title_and_description_are_limited():
    """A question title takes 1000 characters, a description 5000."""
    form = factories.FormFactory()
    client = owner_client(form)
    url = f"/api/v1.0/forms/{form.id}/questions/"

    ok = client.post(
        url, {"type": "short_text", "title": "x" * 1000, "description": "y" * 5000}, format="json"
    )
    long_title = client.post(url, {"type": "short_text", "title": "x" * 1001}, format="json")
    long_description = client.post(
        url, {"type": "short_text", "description": "y" * 5001}, format="json"
    )

    assert ok.status_code == 201
    assert long_title.status_code == 400
    assert long_description.status_code == 400


# Sentry


def test_sentry_scrub_event_removes_bodies_and_answers():
    """Request bodies, cookies and anything named answers/hidden never reach Sentry."""
    event = {
        "request": {
            "url": "https://forms.example.org/api/v1.0/public/forms/abc/responses/",
            "data": {"version": 1, "answers": {"q": "secret"}},
            "cookies": {"forms_rid": "token"},
        },
        "extra": {"sys.argv": ["x"], "payload": {"answers": {"q": "secret"}, "ok": 1}},
        "exception": {"values": [{"stacktrace": {"frames": [{"vars": {"hidden": {"a": "b"}}}]}}]},
    }

    scrubbed = scrub_event(event, {})

    assert "data" not in scrubbed["request"]
    assert "cookies" not in scrubbed["request"]
    assert scrubbed["request"]["url"].endswith("/responses/")
    assert scrubbed["extra"]["payload"] == {"answers": "[Filtered]", "ok": 1}
    frame_vars = scrubbed["exception"]["values"][0]["stacktrace"]["frames"][0]["vars"]
    assert frame_vars == {"hidden": "[Filtered]"}
    assert "secret" not in str(scrubbed)


def test_sentry_scrub_event_deep_value():
    """A pathological nesting does not crash the hook."""
    value = {"a": "b"}
    for _ in range(100):
        value = {"x": value}

    assert scrub_event({"extra": value}, {})


def test_settings_sentry_does_not_send_request_bodies():
    """Sentry is initialised with the hook and without request bodies."""

    class TestSettings(Base):
        """Fake settings with a DSN."""

        SENTRY_DSN = "https://public@sentry.example.org/1"

    with mock.patch("forms_project.settings.sentry_sdk.init") as init:
        TestSettings().post_setup()

    assert init.call_args.kwargs["before_send"] is scrub_event
    assert init.call_args.kwargs["max_request_body_size"] == "never"


# Settings


def test_settings_production_hsts_default():
    """HSTS lasts a year in production."""
    assert Production.SECURE_HSTS_SECONDS == 31536000


def test_settings_num_proxies_default_is_an_int_or_none():
    """DRF only accepts an integer or None."""
    assert Base.REST_FRAMEWORK["NUM_PROXIES"] is None


# Invitations throttle


def test_api_invitations_create_throttled_per_user():
    """A user can only send so many invitations per hour; listing is not throttled."""
    form = factories.FormFactory()
    client = owner_client(form)
    url = f"/api/v1.0/forms/{form.id}/invitations/"

    with (
        mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"invitation": "2/hour"}),
        mock.patch("core.api.viewsets._send_invitation_email"),
    ):
        statuses = [
            client.post(url, {"email": f"u{i}@example.org", "role": "reader"}, format="json")
            for i in range(3)
        ]
        listing = [client.get(url).status_code for _ in range(3)]

    assert [r.status_code for r in statuses] == [201, 201, 429]
    assert listing == [200, 200, 200]


def test_api_invitations_create_throttled_per_day():
    """The daily limit applies even when the hourly one is not reached."""
    form = factories.FormFactory()
    client = owner_client(form)
    url = f"/api/v1.0/forms/{form.id}/invitations/"

    with (
        mock.patch.dict(
            SimpleRateThrottle.THROTTLE_RATES,
            {"invitation": "10/hour", "invitation_daily": "2/day"},
        ),
        mock.patch("core.api.viewsets._send_invitation_email"),
    ):
        statuses = [
            client.post(url, {"email": f"u{i}@example.org", "role": "reader"}, format="json")
            for i in range(3)
        ]

    assert [r.status_code for r in statuses] == [201, 201, 429]


@override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=100)
def test_api_forms_create_body_too_large():
    """The limit applies to every JSON endpoint."""
    client = owner_client(factories.FormFactory())

    response = client.post("/api/v1.0/forms/", {"title": "x" * 500}, format="json")

    assert response.status_code == 413
