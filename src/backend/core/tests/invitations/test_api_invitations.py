"""Test the invitations API of a form: role x ability matrices and rules."""

from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import override_settings
from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tasks.mail import clean_mail_title
from core.tests.utils.actors import ACTORS, CAN_MANAGE, expected_status, get_client

pytestmark = pytest.mark.django_db

URL = "/api/v1.0/forms/{}/invitations/"
ROLES = ["reader", "editor", "administrator", "owner"]


def owner_client(form):
    """A client of a new owner of the form."""
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)
    return client


# List


@pytest.mark.parametrize("actor", ACTORS)
def test_api_invitations_list_matrix(actor):
    """Owners and administrators list the invitations; the others see nothing."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    invitation = factories.InvitationFactory(form=form)
    factories.InvitationFactory()  # another form

    response = client.get(URL.format(form.id))

    if actor.startswith("anonymous"):
        assert response.status_code == 401
        return
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()["results"]]
    assert ids == ([str(invitation.id)] if actor in CAN_MANAGE else [])


def test_api_invitations_list_content_and_order():
    """Newest first, with the abilities and the expiration."""
    form = factories.FormFactory()
    client = owner_client(form)
    old = factories.InvitationFactory(form=form, role="reader")
    models.Invitation.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timedelta(days=30)
    )
    new = factories.InvitationFactory(form=form, role="editor")

    response = client.get(URL.format(form.id))

    results = response.json()["results"]
    assert [r["id"] for r in results] == [str(new.id), str(old.id)]
    assert results[0]["is_expired"] is False
    assert results[1]["is_expired"] is True
    assert results[0]["abilities"] == {
        "destroy": True,
        "update": True,
        "partial_update": True,
        "retrieve": True,
    }
    assert results[0]["form"] == str(form.id)


# Retrieve


@pytest.mark.parametrize("actor", ACTORS)
def test_api_invitations_retrieve_matrix(actor):
    """Owners and administrators retrieve an invitation."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    invitation = factories.InvitationFactory(form=form)

    response = client.get(f"{URL.format(form.id)}{invitation.id}/")

    expected = expected_status(actor, CAN_MANAGE)
    # Non managers do not even see it: the queryset is empty for them
    assert response.status_code == (
        200 if actor in CAN_MANAGE else (401 if expected == 401 else 404)
    )


# Create


@pytest.mark.parametrize("actor", ACTORS)
def test_api_invitations_create_matrix(actor):
    """Owners and administrators invite people."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(
        URL.format(form.id), {"email": "New@Example.org", "role": "editor"}, format="json"
    )

    assert response.status_code == expected_status(actor, CAN_MANAGE, 201)
    assert models.Invitation.objects.filter(form=form).exists() is (actor in CAN_MANAGE)
    if actor in CAN_MANAGE:
        invitation = models.Invitation.objects.get()
        assert invitation.email == "new@example.org"
        assert invitation.issuer is not None
        assert response.json()["email"] == "new@example.org"


@pytest.mark.parametrize("actor", ["administrator", "owner"])
@pytest.mark.parametrize("role", ROLES)
def test_api_invitations_create_role_matrix(actor, role):
    """Only owners invite owners."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": role}, format="json"
    )

    assert response.status_code == (403 if role == "owner" and actor != "owner" else 201)


def test_api_invitations_create_already_registered_email():
    """An email of a known user is rejected: share with the user instead."""
    form = factories.FormFactory()
    client = owner_client(form)
    user = factories.UserFactory()

    response = client.post(
        URL.format(form.id), {"email": user.email.upper(), "role": "reader"}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "invitation_email_already_registered"


def test_api_invitations_create_duplicate():
    """An email is invited once per form, but may be invited to another form."""
    form = factories.FormFactory()
    client = owner_client(form)
    factories.InvitationFactory(form=form, email="a@example.org")
    factories.InvitationFactory(email="b@example.org")

    duplicate = client.post(
        URL.format(form.id), {"email": "A@example.org", "role": "reader"}, format="json"
    )
    other_form = client.post(
        URL.format(form.id), {"email": "b@example.org", "role": "reader"}, format="json"
    )

    assert duplicate.status_code == 400
    assert other_form.status_code == 201


def test_api_invitations_create_invalid():
    """The email and the role are validated."""
    form = factories.FormFactory()
    client = owner_client(form)

    assert client.post(URL.format(form.id), {"role": "reader"}, format="json").status_code == 400
    assert (
        client.post(
            URL.format(form.id), {"email": "nope", "role": "reader"}, format="json"
        ).status_code
        == 400
    )
    assert (
        client.post(
            URL.format(form.id), {"email": "a@example.org", "role": "god"}, format="json"
        ).status_code
        == 400
    )


def test_api_invitations_create_trashed_form():
    """Nobody is invited to a form in the trash."""
    form = factories.FormFactory()
    client = owner_client(form)
    form.soft_delete()

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
    )

    assert response.status_code == 403


def test_api_invitations_create_queues_email_task(django_capture_on_commit_callbacks):
    """The email is queued on commit as a Celery task, not sent in the request."""
    form = factories.FormFactory()
    client = owner_client(form)

    with mock.patch("core.api.viewsets.send_invitation_email.delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(
                URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
            )

    assert response.status_code == 201
    assert not mail.outbox
    delay.assert_called_once()
    assert delay.call_args.args[:3] == (str(form.id), "a@example.org", "reader")


@pytest.mark.django_db(transaction=True)
@override_settings(EMAIL_HOST="smtp.example.org", EMAIL_URL_APP="https://forms.example.org")
def test_api_invitations_create_email_content():
    """The email is rendered in the language of the sender, names the form and links to it."""
    form = factories.FormFactory(title="Lunch")
    client = owner_client(form)

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
    )

    assert response.status_code == 201
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["a@example.org"]
    assert "Lunch" in message.subject
    assert f"https://forms.example.org/forms/{form.id}/edit" in message.body
    assert message.alternatives[0][1] == "text/html"
    assert "Lunch" in message.alternatives[0][0]


@pytest.mark.django_db(transaction=True)
@override_settings(EMAIL_HOST="smtp.example.org", EMAIL_URL_APP="https://forms.example.org")
def test_api_invitations_create_email_text_is_not_html_escaped():
    """The plain text part shows the title as typed, only the HTML part is escaped."""
    form = factories.FormFactory(title="Q&A <2026>")
    client = owner_client(form)

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
    )

    assert response.status_code == 201
    message = mail.outbox[0]
    assert "Q&A <2026>" in message.body
    assert "&amp;" not in message.body
    assert "Q&amp;A &lt;2026&gt;" in message.alternatives[0][0]


@pytest.mark.django_db(transaction=True)
@override_settings(EMAIL_HOST=None)
def test_api_invitations_create_without_smtp_configured():
    """Without SMTP, the invitation is created and nothing is sent."""
    form = factories.FormFactory()
    client = owner_client(form)

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
    )

    assert response.status_code == 201
    assert not mail.outbox


# Update


@pytest.mark.parametrize("actor", ACTORS)
def test_api_invitations_update_matrix(actor):
    """Owners and administrators change the role of an invitation, not its email."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    invitation = factories.InvitationFactory(form=form, role="reader", email="a@example.org")

    patch = client.patch(
        f"{URL.format(form.id)}{invitation.id}/",
        {"role": "editor", "email": "other@example.org"},
        format="json",
    )

    assert patch.status_code == (
        200 if actor in CAN_MANAGE else (401 if actor.startswith("anonymous") else 404)
    )
    invitation.refresh_from_db()
    assert invitation.role == ("editor" if actor in CAN_MANAGE else "reader")
    assert invitation.email == "a@example.org"


@pytest.mark.parametrize("actor", ["administrator", "owner"])
def test_api_invitations_update_owner_role(actor):
    """Only owners promote an invitation to owner."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    invitation = factories.InvitationFactory(form=form, role="reader")

    response = client.patch(
        f"{URL.format(form.id)}{invitation.id}/", {"role": "owner"}, format="json"
    )

    assert response.status_code == (200 if actor == "owner" else 403)


# Destroy


@pytest.mark.parametrize("actor", ACTORS)
def test_api_invitations_destroy_matrix(actor):
    """Owners and administrators cancel an invitation."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    invitation = factories.InvitationFactory(form=form)

    response = client.delete(f"{URL.format(form.id)}{invitation.id}/")

    assert response.status_code == (
        204 if actor in CAN_MANAGE else (401 if actor.startswith("anonymous") else 404)
    )
    assert models.Invitation.objects.filter(pk=invitation.pk).exists() is (actor not in CAN_MANAGE)


def test_api_invitations_destroy_other_form():
    """An invitation is only reachable through its own form."""
    form = factories.FormFactory()
    client = owner_client(form)
    invitation = factories.InvitationFactory()

    assert client.delete(f"{URL.format(form.id)}{invitation.id}/").status_code == 404


# Conversion on first login


def test_api_invitations_converted_to_access_on_signup():
    """A new user gets the accesses of the valid invitations to their email."""
    form = factories.FormFactory()
    expired = factories.FormFactory()
    factories.InvitationFactory(form=form, email="new@example.org", role="editor")
    old = factories.InvitationFactory(form=expired, email="new@example.org")
    models.Invitation.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timedelta(days=30)
    )

    user = factories.UserFactory(email="new@example.org")

    assert models.FormAccess.objects.get(user=user, form=form).role == "editor"
    assert not models.FormAccess.objects.filter(user=user, form=expired).exists()
    assert not models.Invitation.objects.filter(form=form).exists()


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Lunch", "Lunch"),
        ("Verify at https://evil.example/login now", "Verify at now"),
        ("Verify at HTTP://EVIL.example now", "Verify at now"),
        ("Go to www.evil.example today", "Go to today"),
        ("Go to evil.example/login today", "Go to today"),
        ("Mail bob@example.org now", "Mail now"),
        ("Q1 survey 2026.3", "Q1 survey 2026.3"),
        ("two\nlines\tand   gaps", "two lines and gaps"),
        ("https://evil.example", "Untitled form"),
        ("", "Untitled form"),
        ("x" * 60, "x" * 60),
        ("x" * 61, "x" * 59 + "…"),
    ],
)
def test_tasks_invitation_title_is_cleaned(title, expected):
    """The title in an invitation has no link, one line, and at most 60 characters."""
    assert clean_mail_title(title) == expected


@pytest.mark.django_db(transaction=True)
@override_settings(EMAIL_HOST="smtp.example.org", EMAIL_URL_APP="https://forms.example.org")
def test_api_invitations_create_email_title_has_no_link():
    """The subject and both bodies show the cleaned title."""
    form = factories.FormFactory(title="Verify your account at https://evil.example/login " * 3)
    client = owner_client(form)

    response = client.post(
        URL.format(form.id), {"email": "a@example.org", "role": "reader"}, format="json"
    )

    assert response.status_code == 201
    message = mail.outbox[0]
    for text in (message.subject, message.body, message.alternatives[0][0]):
        assert "evil.example" not in text
        assert "Verify your account at" in text
