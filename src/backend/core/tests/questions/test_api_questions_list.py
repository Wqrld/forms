"""Test the list and retrieval of the draft questions of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_RETRIEVE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_list_matrix(actor):
    """Whoever can retrieve the form can list its questions."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form)
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/questions/")

    assert response.status_code == expected_status(actor, CAN_RETRIEVE)
    if actor in CAN_RETRIEVE:
        assert [q["id"] for q in response.json()] == [str(question.id)]


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_retrieve_matrix(actor):
    """Whoever can retrieve the form can retrieve a question."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="Name")
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/questions/{question.id}/")

    assert response.status_code == expected_status(actor, CAN_RETRIEVE)
    if actor in CAN_RETRIEVE:
        assert response.json()["title"] == "Name"


def test_api_questions_list_ordered_and_scoped_to_the_form():
    """Questions come in position order, and only those of the form."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "reader")])
    second = factories.QuestionFactory(form=form, position=1)
    first = factories.QuestionFactory(form=form, position=0)
    factories.QuestionFactory()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/v1.0/forms/{form.id}/questions/")

    assert [q["id"] for q in response.json()] == [str(first.id), str(second.id)]


def test_api_questions_retrieve_of_another_form():
    """A question is only reachable through its own form."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    other = factories.QuestionFactory()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/v1.0/forms/{form.id}/questions/{other.id}/")

    assert response.status_code == 404


def test_api_questions_list_trashed_form():
    """The owner can read the questions of a trashed form, the others cannot see the form."""
    owner, admin = factories.UserFactory(), factories.UserFactory()
    form = factories.FormFactory(users=[(owner, "owner"), (admin, "administrator")])
    form.soft_delete()
    client = APIClient()

    client.force_authenticate(owner)
    assert client.get(f"/api/v1.0/forms/{form.id}/questions/").status_code == 200
    client.force_authenticate(admin)
    assert client.get(f"/api/v1.0/forms/{form.id}/questions/").status_code == 404


def test_api_questions_list_unknown_form():
    """An unknown form is a 404."""
    client = APIClient()
    client.force_authenticate(factories.UserFactory())

    response = client.get("/api/v1.0/forms/6ea0f2c8-5e27-4a1e-a91e-3a1b3a3c0c1f/questions/")

    assert response.status_code == 404
