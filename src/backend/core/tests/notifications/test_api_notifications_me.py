"""Test the notification subscription of the current user in the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_RETRIEVE, expected_status, get_client

pytestmark = pytest.mark.django_db

# Anonymous users cannot subscribe, even through an edit link.
CAN_SUBSCRIBE = CAN_RETRIEVE - {"anonymous_link_reader", "anonymous_link_editor"}


@pytest.mark.parametrize("actor", ACTORS)
def test_api_notifications_me_matrix_retrieve(actor):
    """Logged in users who can see a form can read their subscription (`off` by default)."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/notifications/me/")

    assert response.status_code == expected_status(actor, CAN_SUBSCRIBE)
    if actor in CAN_SUBSCRIBE:
        assert response.json() == {"mode": "off", "include_answers": True}
    assert not models.NotificationSubscription.objects.exists()


@pytest.mark.parametrize("actor", ACTORS)
def test_api_notifications_me_matrix_update(actor):
    """The same users can subscribe."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/notifications/me/",
        {"mode": "each", "include_answers": False},
        format="json",
    )

    assert response.status_code == expected_status(actor, CAN_SUBSCRIBE)
    assert models.NotificationSubscription.objects.filter(form=form).count() == int(
        actor in CAN_SUBSCRIBE
    )


def test_api_notifications_me_update_then_retrieve():
    """A subscription is created, then updated in place, and belongs to the user only."""
    user = factories.UserFactory()
    other = factories.NotificationSubscriptionFactory(mode="each")
    form = factories.FormFactory(users=[(user, "reader"), (other.user, "reader")])
    client = APIClient()
    client.force_authenticate(user)
    url = f"/api/v1.0/forms/{form.id}/notifications/me/"

    first = client.put(url, {"mode": "each", "include_answers": False}, format="json")
    second = client.put(url, {"mode": "off", "include_answers": False}, format="json")

    assert (first.status_code, second.status_code) == (200, 200)
    assert client.get(url).json() == {"mode": "off", "include_answers": False}
    assert models.NotificationSubscription.objects.filter(form=form, user=user).count() == 1
    other.refresh_from_db()
    assert other.mode == "each"


def test_api_notifications_me_update_invalid_mode():
    """An unknown mode is rejected."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/notifications/me/", {"mode": "hourly"}, format="json"
    )

    assert response.status_code == 400


def test_api_notifications_me_deleted_form():
    """A trashed form is not found by a reader."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "reader")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/v1.0/forms/{form.id}/notifications/me/")

    assert response.status_code == 404


def test_api_forms_create_subscribes_the_creator():
    """Creating or duplicating a form subscribes its owner to each response; accesses do not."""
    user = factories.UserFactory()
    client = APIClient()
    client.force_login(user)

    response = client.post("/api/v1.0/forms/", {"title": "Poll"}, format="json")
    form = models.Form.objects.get(pk=response.json()["id"])
    copy = form.duplicate(user)
    factories.FormAccessFactory(form=form, role="editor")

    assert models.NotificationSubscription.objects.filter(mode="each").count() == 2
    assert models.NotificationSubscription.objects.get(form=form).user == user
    assert models.NotificationSubscription.objects.get(form=copy).user == user


def test_api_notifications_me_update_accepts_the_daily_digest():
    """The daily digest is a mode of the subscription."""
    user = factories.UserFactory()
    form = factories.FormAccessFactory(user=user, role="owner").form
    client = APIClient()
    client.force_login(user)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/notifications/me/",
        {"mode": "daily_digest", "include_answers": False},
        format="json",
    )

    assert response.status_code == 200
    assert response.json() == {"mode": "daily_digest", "include_answers": False}
    assert models.NotificationSubscription.objects.get(form=form, user=user).mode == "daily_digest"
