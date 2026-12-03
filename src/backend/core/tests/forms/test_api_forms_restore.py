"""Test the restoration of a trashed form of the forms API."""

from datetime import timedelta

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_OWN, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_restore_matrix(actor):
    """Only the owner can restore a trashed form; for the others it does not exist."""
    form = factories.FormFactory()
    client = get_client(actor, form)
    form.soft_delete()

    response = client.post(f"/api/v1.0/forms/{form.id}/restore/")

    # Nobody but the owner knows about a trashed form.
    assert response.status_code == (200 if actor in CAN_OWN else 404)
    form.refresh_from_db()
    assert (form.deleted_at is None) is (actor in CAN_OWN)


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_restore_matrix_not_trashed(actor):
    """Restoring a form that is not trashed is refused, or a bad request for its owner."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/restore/")

    assert response.status_code == (400 if actor in CAN_OWN else expected_status(actor, set()))


def test_api_forms_restore_content():
    """The restored form is returned, and listed again."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/restore/")

    assert response.status_code == 200
    assert response.json()["deleted_at"] is None
    assert client.get("/api/v1.0/forms/").json()["count"] == 1


def test_api_forms_restore_past_cutoff():
    """A form trashed for too long cannot be restored."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    models.Form.objects.filter(pk=form.pk).update(deleted_at=timezone.now() - timedelta(days=31))
    client = APIClient()
    client.force_authenticate(user)

    assert client.post(f"/api/v1.0/forms/{form.id}/restore/").status_code == 404
