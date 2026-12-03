"""Test the retrieval of a response of the forms API."""

import pytest

from core import factories
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_retrieve_matrix(actor, form):
    """Only the users with an explicit access can retrieve a response."""
    answer = form.responses.get(number=1)
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/responses/{answer.id}/")

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)


def test_api_responses_retrieve_with_the_version_answered(form):
    """A response comes with the schema of the version that it answered."""
    answer = form.responses.get(number=1)
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/{answer.id}/").json()

    assert content["answers"] == {form.name_id: "Ann", form.scale_id: 4}
    assert content["version"] == 1
    assert content["schema"] == form.current_version.schema


def test_api_responses_retrieve_response_of_another_form(form):
    """A response is looked up in the form of the url."""
    other = factories.ResponseFactory()
    client = get_client("owner", form)

    assert client.get(f"/api/v1.0/forms/{form.id}/responses/{other.id}/").status_code == 404
