"""Test marking forms as favorite in the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_DUPLICATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_favorite_matrix_mark(actor):
    """Logged in users who can see a form can mark it as favorite."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/favorite/")

    assert response.status_code == expected_status(actor, CAN_DUPLICATE, 201)
    assert models.FormFavorite.objects.filter(form=form).exists() is (actor in CAN_DUPLICATE)


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_favorite_matrix_unmark(actor):
    """The same users can unmark it."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/favorite/")

    assert response.status_code == expected_status(actor, CAN_DUPLICATE, 200)


def test_api_forms_favorite_mark_twice():
    """Marking a favorite again changes nothing."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "reader")])
    client = APIClient()
    client.force_authenticate(user)

    first = client.post(f"/api/v1.0/forms/{form.id}/favorite/")
    second = client.post(f"/api/v1.0/forms/{form.id}/favorite/")

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json()["is_favorite"] is True
    assert models.FormFavorite.objects.count() == 1


def test_api_forms_favorite_unmark():
    """Unmarking removes the favorite of the user only."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "reader")])
    factories.FormFavoriteFactory(form=form, user=user)
    other = factories.FormFavoriteFactory(form=form)
    client = APIClient()
    client.force_authenticate(user)

    response = client.delete(f"/api/v1.0/forms/{form.id}/favorite/")

    assert response.status_code == 200
    assert response.json()["is_favorite"] is False
    assert list(models.FormFavorite.objects.all()) == [other]
