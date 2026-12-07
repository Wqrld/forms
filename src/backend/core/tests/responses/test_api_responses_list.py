"""Test the list of the responses of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_list_matrix(actor, form):
    """Only the users with an explicit access can list the responses."""
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/responses/")

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)
    if actor in CAN_LIST_RESPONSES:
        assert response.json()["count"] == 2


def test_api_responses_list_rows(form):
    """Responses are rows with their answers by question id, the latest first."""
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/").json()

    assert [row["number"] for row in content["results"]] == [2, 1]
    assert content["results"][1] == {
        "id": str(form.responses.get(number=1).id),
        "number": 1,
        "submitted_at": form.responses.get(number=1)
        .submitted_at.isoformat()
        .replace("+00:00", "Z"),
        "respondent_email": "ann@example.org",
        "answers": {form.name_id: "Ann", form.scale_id: 4},
        "hidden_values": {},
    }


def test_api_responses_list_only_the_responses_of_the_form(form):
    """The responses of other forms are not listed."""
    factories.ResponseFactory()
    client = get_client("owner", form)

    assert client.get(f"/api/v1.0/forms/{form.id}/responses/").json()["count"] == 2


def test_api_responses_list_pagination(form):
    """The list is paginated."""
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/?page_size=1&page=2").json()

    assert content["count"] == 2
    assert [row["number"] for row in content["results"]] == [1]


def test_api_responses_list_ordering(form):
    """Responses can be ordered by number."""
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/?ordering=number").json()

    assert [row["number"] for row in content["results"]] == [1, 2]


def test_api_responses_list_submitted_after(form):
    """Responses can be filtered by submission date."""
    first = form.responses.get(number=1)
    second = form.responses.get(number=2)
    first.submitted_at = second.submitted_at.replace(year=2020)
    first.save()
    client = get_client("owner", form)

    url = f"/api/v1.0/forms/{form.id}/responses/?submitted_after=2021-01-01T00:00:00Z"
    content = client.get(url).json()

    assert [row["number"] for row in content["results"]] == [2]


@pytest.mark.parametrize("query,numbers", [("bob", [2]), ("ANN@example", [1]), ("zzz", [])])
def test_api_responses_list_search(form, query, numbers):
    """Responses can be searched in the answers and the respondent email."""
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/?q={query}").json()

    assert [row["number"] for row in content["results"]] == numbers


def test_api_responses_list_trashed_form(form):
    """The responses of a form in the trash are not served."""
    form.soft_delete()
    client = get_client("owner", form)

    assert client.get(f"/api/v1.0/forms/{form.id}/responses/").status_code == 403


def test_api_responses_list_unknown_form():
    """A form that does not exist has no responses."""
    client = APIClient()
    client.force_authenticate(factories.UserFactory())

    assert client.get(f"/api/v1.0/forms/{factories.FormFactory().id}/responses/").status_code == 403
    assert (
        client.get("/api/v1.0/forms/aa0aa000-0000-0000-0000-000000000000/responses/").status_code
        == 404
    )
