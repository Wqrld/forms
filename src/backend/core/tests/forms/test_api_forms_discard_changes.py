"""Test discarding the draft changes of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_discard_changes_matrix(actor):
    """Editors, administrators and owners can discard the draft changes."""
    form = factories.FormFactory(title="Published")
    factories.QuestionFactory(form=form)
    form.publish(form.creator)
    form.title = "Draft"
    form.save()
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/discard-changes/")

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    form.refresh_from_db()
    assert form.title == ("Published" if actor in CAN_UPDATE else "Draft")


def test_api_forms_discard_changes_restores_the_published_draft():
    """The draft questions go back to the current version."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    question = factories.QuestionFactory(form=form, title="Before")
    form.publish(user)
    question.title = "After"
    question.save()
    factories.QuestionFactory(form=form, position=1)
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/discard-changes/")

    assert response.status_code == 200
    content = response.json()
    assert [(q["id"], q["title"]) for q in content["questions"]] == [(str(question.id), "Before")]
    assert content["has_unpublished_changes"] is False


def test_api_forms_discard_changes_never_published():
    """A form that was never published has nothing to go back to."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/discard-changes/")

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "form_never_published"
