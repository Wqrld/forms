"""Test the publication of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_publish_matrix(actor):
    """Editors, administrators and owners can publish a form."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form)
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/publish/")

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    assert form.versions.exists() is (actor in CAN_UPDATE)


def test_api_forms_publish_snapshot():
    """Publishing freezes the draft in a numbered version and publishes the form."""
    user = factories.UserFactory()
    form = factories.FormFactory(title="Poll", users=[(user, "editor")])
    question = factories.QuestionFactory(form=form, title="Name")
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/publish/")

    assert response.status_code == 200
    content = response.json()
    assert content["status"] == "published"
    assert content["current_version"] == 1
    assert content["has_unpublished_changes"] is False
    version = form.versions.get()
    assert version.published_by == user
    assert [q["id"] for q in version.schema["questions"]] == [str(question.id)]


def test_api_forms_publish_nothing_new():
    """A form with no change since its last publication cannot be published again."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    factories.QuestionFactory(form=form)
    client = APIClient()
    client.force_authenticate(user)
    client.post(f"/api/v1.0/forms/{form.id}/publish/")

    response = client.post(f"/api/v1.0/forms/{form.id}/publish/")

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "form_nothing_to_publish"
    assert models.FormVersion.objects.count() == 1


def test_api_forms_publish_new_version_after_change():
    """A change of the draft allows a new version."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    factories.QuestionFactory(form=form)
    client = APIClient()
    client.force_authenticate(user)
    client.post(f"/api/v1.0/forms/{form.id}/publish/")
    client.patch(f"/api/v1.0/forms/{form.id}/", {"title": "New"}, format="json", HTTP_IF_MATCH="1")

    response = client.post(f"/api/v1.0/forms/{form.id}/publish/")

    assert response.status_code == 200
    assert response.json()["current_version"] == 2
