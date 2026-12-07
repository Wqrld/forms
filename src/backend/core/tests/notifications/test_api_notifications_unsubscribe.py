"""Test the signed unsubscribe link of the notification mails."""

from unittest import mock

import pytest
from rest_framework.test import APIClient

from core import factories, notifications

pytestmark = pytest.mark.django_db

URL = "/api/v1.0/notifications/unsubscribe/"


def test_api_notifications_unsubscribe_get_changes_nothing():
    """GET tells which form the link is about, without turning anything off (prefetch-safe)."""
    subscription = factories.NotificationSubscriptionFactory(mode="each")
    token = notifications.make_unsubscribe_token(subscription)

    response = APIClient().get(URL, {"t": token})

    assert response.status_code == 200
    assert response.json() == {"form_title": subscription.form.title, "mode": "each"}
    subscription.refresh_from_db()
    assert subscription.mode == "each"


def test_api_notifications_unsubscribe_post():
    """POST turns the mails of that subscription off, without being logged in."""
    subscription = factories.NotificationSubscriptionFactory(mode="each")
    other = factories.NotificationSubscriptionFactory(mode="each", form=subscription.form)
    token = notifications.make_unsubscribe_token(subscription)

    response = APIClient(enforce_csrf_checks=True).post(f"{URL}?t={token}")

    assert response.status_code == 200
    assert response.json()["mode"] == "off"
    subscription.refresh_from_db()
    other.refresh_from_db()
    assert (subscription.mode, other.mode) == ("off", "each")


@pytest.mark.parametrize("method", ["get", "post"])
def test_api_notifications_unsubscribe_tampered(method):
    """A modified or missing token is rejected."""
    subscription = factories.NotificationSubscriptionFactory(mode="each")
    other = factories.NotificationSubscriptionFactory(mode="each")
    token = notifications.make_unsubscribe_token(subscription)
    forged = token.replace(str(subscription.pk), str(other.pk))
    client = APIClient()

    for params in ({"t": forged}, {"t": token[:-2]}, {"t": ""}, {}):
        response = getattr(client, method)(URL, params)
        assert response.status_code == 400
        assert response.json()["errors"][0]["attr"] == "t"
    subscription.refresh_from_db()
    other.refresh_from_db()
    assert (subscription.mode, other.mode) == ("each", "each")


def test_api_notifications_unsubscribe_expired(settings):
    """A token older than the maximum age is rejected."""
    settings.NOTIFICATION_UNSUBSCRIBE_MAX_AGE = 60
    subscription = factories.NotificationSubscriptionFactory(mode="each")
    token = notifications.make_unsubscribe_token(subscription)

    with mock.patch("time.time", return_value=__import__("time").time() + 120):
        response = APIClient().post(URL, {"t": token})

    assert response.status_code == 400
    subscription.refresh_from_db()
    assert subscription.mode == "each"


def test_api_notifications_unsubscribe_deleted_subscription():
    """A valid token of a subscription that no longer exists is rejected."""
    subscription = factories.NotificationSubscriptionFactory()
    token = notifications.make_unsubscribe_token(subscription)
    subscription.delete()

    response = APIClient().get(URL, {"t": token})

    assert response.status_code == 400
