"""Test the deletion of all the responses of a form in the forms API."""

import pytest

from core import factories, models
from core.tests.utils.actors import (
    ACTORS,
    CAN_DELETE_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_delete_all_matrix(actor, form):
    """Only administrators and owners can delete all the responses."""
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/responses/delete-all/")

    assert response.status_code == expected_status(actor, CAN_DELETE_RESPONSES, success=204)
    assert form.responses.count() == (0 if actor in CAN_DELETE_RESPONSES else 2)


def test_api_responses_delete_all_resets_the_counters(form):
    """The counters of the form are reset, and the other forms are left alone."""
    other = factories.ResponseFactory()
    form.last_response_at = form.responses.first().submitted_at
    form.save()
    client = get_client("owner", form)

    client.post(f"/api/v1.0/forms/{form.id}/responses/delete-all/")

    form.refresh_from_db()
    assert form.response_count == 0
    assert form.last_response_at is None
    assert models.Response.objects.filter(pk=other.pk).exists()


def test_api_responses_delete_all_without_responses():
    """Deleting the responses of a form that has none succeeds."""
    form = factories.FormFactory()
    client = get_client("owner", form)

    response = client.post(f"/api/v1.0/forms/{form.id}/responses/delete-all/")

    assert response.status_code == 204


def test_api_responses_delete_all_deleted_form(form):
    """The responses of a trashed form cannot be deleted."""
    client = get_client("owner", form)
    form.soft_delete()

    response = client.post(f"/api/v1.0/forms/{form.id}/responses/delete-all/")

    assert response.status_code == 403
    assert form.responses.count() == 2
