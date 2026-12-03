"""Test the duplication of questions in the draft of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_duplicate_matrix(actor):
    """Editors, administrators and owners can duplicate questions."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form)
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/questions/{question.id}/duplicate/")

    assert response.status_code == expected_status(actor, CAN_UPDATE, 201)
    assert form.questions.count() == (2 if actor in CAN_UPDATE else 1)


def test_api_questions_duplicate_content():
    """The copy comes right after the original, with a new id."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    original = factories.SingleChoiceQuestionFactory(form=form, position=0, title="Pick")
    last = factories.QuestionFactory(form=form, position=1)
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/questions/{original.id}/duplicate/")

    assert response.status_code == 201
    content = response.json()
    form.refresh_from_db()
    assert content["id"] != str(original.id)
    assert (content["title"], content["type"], content["position"]) == ("Pick", "single_choice", 1)
    assert content["config"] == original.config
    assert content["draft_revision"] == form.draft_revision
    assert [str(pk) for pk in form.questions.values_list("pk", flat=True)] == [
        str(original.id),
        content["id"],
        str(last.id),
    ]


def test_api_questions_duplicate_limit(settings):
    """A duplicate counts in the maximum number of questions."""
    settings.FORMS_MAX_QUESTIONS = 1
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    question = factories.QuestionFactory(form=form)
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/questions/{question.id}/duplicate/")

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "form_max_questions"
