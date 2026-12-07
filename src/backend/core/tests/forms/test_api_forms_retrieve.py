"""Test the retrieval of a form of the forms API."""

from datetime import timedelta

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_RETRIEVE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_retrieve_matrix(actor):
    """Everyone with a role or an edit link can retrieve the form."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/")

    assert response.status_code == expected_status(actor, CAN_RETRIEVE)


def test_api_forms_retrieve_content():
    """The form comes with its draft questions in order, settings and abilities."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    second = factories.QuestionFactory(form=form, position=1, title="Second")
    first = factories.SingleChoiceQuestionFactory(form=form, position=0, title="First")
    version = factories.FormVersionFactory(form=form)
    form.current_version = version
    form.status = "published"
    form.save()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/v1.0/forms/{form.id}/")

    assert response.status_code == 200
    content = response.json()
    assert content["id"] == str(form.id)
    assert content["slug"] == form.slug
    assert content["status"] == "published"
    assert content["current_version"] == version.number
    assert content["user_role"] == "editor"
    assert content["draft_revision"] == form.draft_revision
    assert content["settings"] == models.FormSettings().model_dump()
    assert content["abilities"] == form.get_abilities(user)
    assert [q["id"] for q in content["questions"]] == [str(first.id), str(second.id)]
    assert content["questions"][0] == {
        "id": str(first.id),
        "position": 0,
        "type": "single_choice",
        "title": "First",
        "description": "",
        "required": False,
        "config": first.config,
        "validation": None,
        "key": "first",
    }


def test_api_forms_retrieve_trashed_owner():
    """The owner can still retrieve a trashed form, to restore it."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    response = client.get(f"/api/v1.0/forms/{form.id}/")

    assert response.status_code == 200
    assert response.json()["abilities"]["restore"] is True
    assert response.json()["abilities"]["update"] is False


@pytest.mark.parametrize("role", ["reader", "editor", "administrator"])
def test_api_forms_retrieve_trashed_not_owner(role):
    """A trashed form does not exist for those who do not own it."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, role)])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    assert client.get(f"/api/v1.0/forms/{form.id}/").status_code == 404


def test_api_forms_retrieve_trashed_past_cutoff():
    """A form trashed for too long is gone, even for its owner."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    models.Form.objects.filter(pk=form.pk).update(deleted_at=timezone.now() - timedelta(days=31))
    client = APIClient()
    client.force_authenticate(user)

    assert client.get(f"/api/v1.0/forms/{form.id}/").status_code == 404


def test_api_forms_retrieve_hard_deleted():
    """A hard deleted form is gone, even for its owner."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    form.hard_delete()
    client = APIClient()
    client.force_authenticate(user)

    assert client.get(f"/api/v1.0/forms/{form.id}/").status_code == 404


def test_api_forms_retrieve_unknown():
    """An unknown form is a 404."""
    client = APIClient()
    client.force_authenticate(factories.UserFactory())

    response = client.get("/api/v1.0/forms/6ea0f2c8-5e27-4a1e-a91e-3a1b3a3c0c1f/")

    assert response.status_code == 404
