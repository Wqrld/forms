"""Test the deletion (to the trash) of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_MANAGE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_destroy_matrix(actor):
    """Administrators and owners can move a form to the trash."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/")

    assert response.status_code == expected_status(actor, CAN_MANAGE, 204)
    form.refresh_from_db()
    assert (form.deleted_at is not None) is (actor in CAN_MANAGE)


def test_api_forms_destroy_is_soft():
    """The form, its questions and its responses are kept."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    question = factories.QuestionFactory(form=form)
    client = APIClient()
    client.force_authenticate(user)

    client.delete(f"/api/v1.0/forms/{form.id}/")

    assert models.Form.objects.filter(pk=form.pk, hard_deleted_at__isnull=True).exists()
    assert models.Question.objects.filter(pk=question.pk).exists()
    assert client.get("/api/v1.0/forms/").json()["count"] == 0


def test_api_forms_destroy_already_trashed():
    """A trashed form cannot be deleted again."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    assert client.delete(f"/api/v1.0/forms/{form.id}/").status_code == 403
