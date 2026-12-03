"""Test the deletion of a response of the forms API."""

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
def test_api_responses_destroy_matrix(actor, form):
    """Only administrators and owners can delete a response."""
    answer = form.responses.get(number=1)
    client = get_client(actor, form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/responses/{answer.id}/")

    assert response.status_code == expected_status(actor, CAN_DELETE_RESPONSES, success=204)
    assert models.Response.objects.filter(pk=answer.pk).exists() is (
        actor not in CAN_DELETE_RESPONSES
    )


def test_api_responses_destroy_updates_the_counter(form):
    """Deleting a response decrements the counter of the form."""
    client = get_client("owner", form)

    client.delete(f"/api/v1.0/forms/{form.id}/responses/{form.responses.get(number=1).id}/")

    form.refresh_from_db()
    assert form.response_count == 1


def test_api_responses_destroy_response_of_another_form(form):
    """A response of another form cannot be deleted through this one."""
    other = factories.ResponseFactory()
    client = get_client("owner", form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/responses/{other.id}/")

    assert response.status_code == 404
    assert models.Response.objects.filter(pk=other.pk).exists()
