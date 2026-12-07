"""Test the accesses API of a form: role x ability matrices and role rules."""

from unittest import mock

from django.core import mail
from django.test import override_settings

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_MANAGE, expected_status, get_client

pytestmark = pytest.mark.django_db

URL = "/api/v1.0/forms/{}/accesses/"
ROLES = ["reader", "editor", "administrator", "owner"]
CAN_LIST = {"reader", "editor", "administrator", "owner", "team_editor"}


def owner_client(form):
    """A client of a new owner of the form."""
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)
    return client


# List


@pytest.mark.parametrize("actor", ACTORS)
def test_api_accesses_list_matrix(actor):
    """Who has a role lists the accesses; the others get nothing (or 401 if anonymous)."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role="owner")

    response = client.get(URL.format(form.id))

    if actor.startswith("anonymous"):
        assert response.status_code == 401
        return
    assert response.status_code == 200
    ids = {access["id"] for access in response.json()}
    assert (str(target.id) in ids) is (actor in CAN_LIST)
    if actor not in CAN_LIST:
        assert ids == set()


def test_api_accesses_list_unprivileged_sees_privileged_without_email():
    """Readers and editors only see owners and administrators, and not their email."""
    form = factories.FormFactory()
    client = get_client("editor", form)
    admin = factories.FormAccessFactory(form=form, role="administrator")
    other = factories.FormAccessFactory(form=form, role="reader")

    response = client.get(URL.format(form.id))

    assert response.status_code == 200
    ids = {access["id"] for access in response.json()}
    assert str(admin.id) in ids
    assert str(other.id) not in ids
    for access in response.json():
        assert "email" not in access["user"]


@pytest.mark.parametrize("actor", ["administrator", "owner"])
def test_api_accesses_list_managers_see_everything(actor):
    """Owners and administrators list every access, with the emails and abilities."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    reader = factories.FormAccessFactory(form=form, role="reader")

    response = client.get(URL.format(form.id))

    assert response.status_code == 200
    by_id = {access["id"]: access for access in response.json()}
    assert len(by_id) == 2
    assert by_id[str(reader.id)]["user"]["email"] == reader.user.email
    assert by_id[str(reader.id)]["abilities"]["destroy"] is True


def test_api_accesses_list_team_access():
    """Team accesses are listed with their team name."""
    form = factories.FormFactory()
    client = owner_client(form)
    factories.FormAccessFactory(form=form, user=None, team="team-a", role="editor")

    response = client.get(URL.format(form.id))

    assert {a["team"] for a in response.json()} == {"", "team-a"}


def test_api_accesses_list_other_form_not_leaked():
    """Accesses of another form are never listed."""
    form = factories.FormFactory()
    client = owner_client(form)
    factories.FormAccessFactory(role="owner")

    assert len(client.get(URL.format(form.id)).json()) == 1


def test_api_accesses_list_unknown_form():
    """A form that does not exist gives a 404."""
    client = owner_client(factories.FormFactory())

    assert client.get(URL.format("11111111-1111-1111-1111-111111111111")).status_code == 404


# Retrieve


@pytest.mark.parametrize("actor", ACTORS)
def test_api_accesses_retrieve_matrix(actor):
    """Owners and administrators retrieve any access."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role="reader")

    response = client.get(f"{URL.format(form.id)}{target.id}/")

    assert response.status_code == expected_status(actor, CAN_MANAGE)
    if actor in CAN_MANAGE:
        assert response.json()["user"]["email"] == target.user.email


def test_api_accesses_retrieve_own_access():
    """Anybody retrieves their own access."""
    form = factories.FormFactory()
    user = factories.UserFactory()
    access = factories.FormAccessFactory(form=form, user=user, role="reader")
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"{URL.format(form.id)}{access.id}/")

    assert response.status_code == 200
    assert response.json()["abilities"]["destroy"] is False


# Create


@pytest.mark.parametrize("actor", ACTORS)
def test_api_accesses_create_matrix(actor):
    """Owners and administrators grant accesses."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    user = factories.UserFactory()

    response = client.post(
        URL.format(form.id), {"user_id": str(user.id), "role": "editor"}, format="json"
    )

    assert response.status_code == expected_status(actor, CAN_MANAGE, 201)
    assert models.FormAccess.objects.filter(form=form, user=user).exists() is (actor in CAN_MANAGE)


@pytest.mark.parametrize("actor", ["administrator", "owner"])
@pytest.mark.parametrize("role", ROLES)
def test_api_accesses_create_role_matrix(actor, role):
    """Only owners grant the owner role."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    user = factories.UserFactory()

    response = client.post(
        URL.format(form.id), {"user_id": str(user.id), "role": role}, format="json"
    )

    assert response.status_code == (403 if role == "owner" and actor != "owner" else 201)


def test_api_accesses_create_team():
    """An access can target a team."""
    form = factories.FormFactory()
    client = owner_client(form)

    response = client.post(URL.format(form.id), {"team": "team-b", "role": "reader"}, format="json")

    assert response.status_code == 201
    assert response.json()["team"] == "team-b"
    assert models.FormAccess.objects.filter(form=form, team="team-b").exists()


def test_api_accesses_create_missing_target():
    """Either a user or a team is needed."""
    client = owner_client(form := factories.FormFactory())

    response = client.post(URL.format(form.id), {"role": "reader"}, format="json")

    assert response.status_code == 400


def test_api_accesses_create_user_and_team():
    """A user and a team cannot be set together."""
    client = owner_client(form := factories.FormFactory())
    user = factories.UserFactory()

    response = client.post(
        URL.format(form.id), {"user_id": str(user.id), "team": "t", "role": "reader"}, format="json"
    )

    assert response.status_code == 400


def test_api_accesses_create_duplicate():
    """A user cannot be given two accesses."""
    client = owner_client(form := factories.FormFactory())
    access = factories.FormAccessFactory(form=form, role="reader")

    response = client.post(
        URL.format(form.id), {"user_id": str(access.user_id), "role": "editor"}, format="json"
    )

    assert response.status_code == 400
    assert models.FormAccess.objects.filter(user=access.user, form=form).count() == 1


def test_api_accesses_create_unknown_user_and_invalid_role():
    """Unknown users and roles are rejected."""
    client = owner_client(form := factories.FormFactory())
    user = factories.UserFactory()

    unknown = client.post(
        URL.format(form.id),
        {"user_id": "11111111-1111-1111-1111-111111111111", "role": "reader"},
        format="json",
    )
    invalid = client.post(
        URL.format(form.id), {"user_id": str(user.id), "role": "god"}, format="json"
    )

    assert unknown.status_code == 400
    assert invalid.status_code == 400


def test_api_accesses_create_trashed_form():
    """Accesses of a form in the trash cannot be managed."""
    client = owner_client(form := factories.FormFactory())
    form.soft_delete()
    user = factories.UserFactory()

    response = client.post(
        URL.format(form.id), {"user_id": str(user.id), "role": "reader"}, format="json"
    )

    assert response.status_code == 403


def test_api_accesses_create_queues_email_task(django_capture_on_commit_callbacks):
    """The email is queued on commit as a Celery task, not sent in the request."""
    form = factories.FormFactory(title="Lunch")
    client = owner_client(form)
    user = factories.UserFactory(email="bob@example.org")

    with mock.patch("core.api.viewsets.send_invitation_email.delay") as delay:
        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(
                URL.format(form.id), {"user_id": str(user.id), "role": "editor"}, format="json"
            )

    assert response.status_code == 201
    assert not mail.outbox
    delay.assert_called_once()
    assert delay.call_args.args[:3] == (str(form.id), "bob@example.org", "editor")


@pytest.mark.django_db(transaction=True)
@override_settings(EMAIL_HOST="smtp.example.org", EMAIL_URL_APP="https://forms.example.org")
def test_api_accesses_create_email_content():
    """The email names the form and links to it."""
    form = factories.FormFactory(title="Lunch")
    client = owner_client(form)
    user = factories.UserFactory(email="bob@example.org")

    response = client.post(
        URL.format(form.id), {"user_id": str(user.id), "role": "editor"}, format="json"
    )

    assert response.status_code == 201
    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == ["bob@example.org"]
    assert "Lunch" in message.subject
    assert f"https://forms.example.org/forms/{form.id}/edit" in message.body
    assert "editor" in message.body


# Update


@pytest.mark.parametrize("actor", ACTORS)
def test_api_accesses_update_matrix(actor):
    """Owners and administrators change the role of an access."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role="reader")

    response = client.patch(f"{URL.format(form.id)}{target.id}/", {"role": "editor"}, format="json")
    put = client.put(f"{URL.format(form.id)}{target.id}/", {"role": "editor"}, format="json")

    assert response.status_code == expected_status(actor, CAN_MANAGE)
    assert put.status_code == expected_status(actor, CAN_MANAGE)
    target.refresh_from_db()
    assert target.role == ("editor" if actor in CAN_MANAGE else "reader")


@pytest.mark.parametrize("actor", ["administrator", "owner"])
@pytest.mark.parametrize("current", ROLES)
@pytest.mark.parametrize("new", ROLES)
def test_api_accesses_update_role_matrix(actor, current, new):
    """Only owners set or change the owner role; the last owner never changes."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role=current)

    response = client.patch(f"{URL.format(form.id)}{target.id}/", {"role": new}, format="json")

    allowed = actor == "owner" or "owner" not in (current, new)
    assert response.status_code == (200 if allowed else 403)
    target.refresh_from_db()
    assert target.role == (new if allowed else current)


def test_api_accesses_update_last_owner_cannot_be_demoted():
    """The last owner keeps the role."""
    form = factories.FormFactory()
    user = factories.UserFactory()
    access = factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(f"{URL.format(form.id)}{access.id}/", {"role": "reader"}, format="json")

    assert response.status_code == 403
    access.refresh_from_db()
    assert access.role == "owner"


def test_api_accesses_update_owner_can_demote_another_owner():
    """With two owners, one can demote the other."""
    form = factories.FormFactory()
    client = owner_client(form)
    other = factories.FormAccessFactory(form=form, role="owner")

    response = client.patch(f"{URL.format(form.id)}{other.id}/", {"role": "reader"}, format="json")

    assert response.status_code == 200


def test_api_accesses_update_cannot_change_user_or_team():
    """The target of an access is fixed."""
    form = factories.FormFactory()
    client = owner_client(form)
    target = factories.FormAccessFactory(form=form, role="reader")
    user = factories.UserFactory()

    response = client.patch(
        f"{URL.format(form.id)}{target.id}/",
        {"user_id": str(user.id), "team": "x", "role": "editor"},
        format="json",
    )

    assert response.status_code == 200
    target.refresh_from_db()
    assert target.role == "editor"
    assert target.team == ""
    assert target.user != user


def test_api_accesses_update_access_of_another_form():
    """An access is only reachable through its own form."""
    form = factories.FormFactory()
    client = owner_client(form)
    target = factories.FormAccessFactory(role="reader")

    response = client.patch(f"{URL.format(form.id)}{target.id}/", {"role": "editor"}, format="json")

    assert response.status_code == 404


# Destroy


@pytest.mark.parametrize("actor", ACTORS)
def test_api_accesses_destroy_matrix(actor):
    """Owners and administrators remove an access."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role="reader")

    response = client.delete(f"{URL.format(form.id)}{target.id}/")

    assert response.status_code == expected_status(actor, CAN_MANAGE, 204)
    assert models.FormAccess.objects.filter(pk=target.pk).exists() is (actor not in CAN_MANAGE)


@pytest.mark.parametrize("actor", ["administrator", "owner"])
def test_api_accesses_destroy_owner_access(actor):
    """Only an owner removes an owner."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    target = factories.FormAccessFactory(form=form, role="owner")

    response = client.delete(f"{URL.format(form.id)}{target.id}/")

    assert response.status_code == (204 if actor == "owner" else 403)


def test_api_accesses_destroy_last_owner():
    """The last owner cannot be removed."""
    form = factories.FormFactory()
    user = factories.UserFactory()
    access = factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)

    response = client.delete(f"{URL.format(form.id)}{access.id}/")

    assert response.status_code == 403
    assert models.FormAccess.objects.filter(pk=access.pk).exists()
