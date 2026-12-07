"""Test resetting the respond link of a form in the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_MANAGE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_regenerate_slug_matrix(actor):
    """Only administrators and owners can reset the respond link."""
    form = factories.FormFactory()
    old_slug = form.slug
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/regenerate-slug/")

    assert response.status_code == expected_status(actor, CAN_MANAGE)
    form.refresh_from_db()
    if actor in CAN_MANAGE:
        assert form.slug != old_slug
        assert len(form.slug) <= 16
        assert response.json()["slug"] == form.slug
        assert response.json()["id"] == str(form.id)
    else:
        assert form.slug == old_slug


def test_api_forms_regenerate_slug_invalidates_the_old_link():
    """The previous slug does not resolve any more, the new one does."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.publish(user)
    old_slug = form.slug
    client = APIClient()
    client.force_authenticate(user)
    assert APIClient().get(f"/api/v1.0/public/forms/{old_slug}/").status_code == 200

    response = client.post(f"/api/v1.0/forms/{form.id}/regenerate-slug/")

    new_slug = response.json()["slug"]
    assert APIClient().get(f"/api/v1.0/public/forms/{old_slug}/").status_code == 404
    assert APIClient().get(f"/api/v1.0/public/forms/{new_slug}/").status_code == 200


def test_api_forms_regenerate_slug_deleted_form():
    """The owner of a trashed form cannot reset its link; others do not know it."""
    owner = factories.UserFactory()
    form = factories.FormFactory(users=[(owner, "owner")])
    old_slug = form.slug
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(owner)

    assert client.post(f"/api/v1.0/forms/{form.id}/regenerate-slug/").status_code == 403

    stranger = APIClient()
    stranger.force_authenticate(factories.UserFactory())
    assert stranger.post(f"/api/v1.0/forms/{form.id}/regenerate-slug/").status_code == 404
    form.refresh_from_db()
    assert form.slug == old_slug


def test_api_forms_regenerate_slug_is_throttled():
    """A user can reset links at most 5 times per minute."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    statuses = [
        client.post(f"/api/v1.0/forms/{form.id}/regenerate-slug/").status_code for _ in range(6)
    ]

    assert statuses == [200] * 5 + [429]
