"""Test the permanent deletion of a trashed form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_OWN, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_hard_delete_matrix(actor):
    """Only the owner can permanently delete a trashed form; for the others it does not exist."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    form.soft_delete()

    response = client.delete(f"/api/v1.0/forms/{form.id}/hard-delete/")

    assert response.status_code == (204 if actor in CAN_OWN else 404)
    form.refresh_from_db()
    assert (form.hard_deleted_at is not None) is (actor in CAN_OWN)


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_hard_delete_matrix_not_trashed(actor):
    """A form that is not in the trash cannot be permanently deleted."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/hard-delete/")

    assert response.status_code == (400 if actor in CAN_OWN else expected_status(actor, set()))
    form.refresh_from_db()
    assert form.hard_deleted_at is None


def test_api_forms_hard_delete_hides_the_form():
    """A permanently deleted form is gone for good."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    client.delete(f"/api/v1.0/forms/{form.id}/hard-delete/")

    assert client.post(f"/api/v1.0/forms/{form.id}/restore/").status_code == 404
    assert client.get("/api/v1.0/forms/trashbin/").json()["count"] == 0
