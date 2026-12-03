"""Test the update of questions in the draft of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_update_matrix(actor):
    """Editors, administrators and owners can update questions."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="Before")
    client = get_client(actor, form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"title": "After"}, format="json"
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    question.refresh_from_db()
    assert question.title == ("After" if actor in CAN_UPDATE else "Before")


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_update_matrix_full(actor):
    """A full update follows the same rules."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form)
    client = get_client(actor, form)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/",
        {"type": "long_text", "title": "After"},
        format="json",
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)


def _setup():
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)
    return form, client


def test_api_questions_update_bumps_the_revision():
    """An update returns the question and the new draft revision."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/",
        {"title": "After", "required": True},
        format="json",
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert response.json()["title"] == "After"
    assert response.json()["required"] is True
    assert response.json()["draft_revision"] == form.draft_revision
    assert form.has_unpublished_changes is True


def test_api_questions_update_position_is_read_only():
    """Positions are changed by reordering only."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form, position=0)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"position": 5}, format="json"
    )

    assert response.status_code == 200
    question.refresh_from_db()
    assert question.position == 0


def test_api_questions_update_invalid_config():
    """The config is validated against the type."""
    form, client = _setup()
    question = factories.SingleChoiceQuestionFactory(form=form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/",
        {"config": {"options": []}},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == "config"


def test_api_questions_update_type_conversion_keeps_compatible_config():
    """Between choice types the options are kept, and what the new type ignores is dropped."""
    form, client = _setup()
    question = factories.QuestionFactory(
        form=form,
        type="multiple_choice",
        config={
            "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}],
            "allow_other": True,
            "min_selected": 1,
        },
    )

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"type": "dropdown"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["type"] == "dropdown"
    assert response.json()["config"] == {
        "options": [{"id": "a", "label": "A"}, {"id": "b", "label": "B"}]
    }


def test_api_questions_update_type_conversion_resets_validation():
    """A validation rule of the previous type is dropped on a type change."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form, validation={"kind": "number", "min": 0})

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"type": "long_text"}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["validation"] is None


def test_api_questions_update_type_conversion_incompatible():
    """A conversion that leaves an invalid config is refused."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/",
        {"type": "single_choice"},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == "config"
    question.refresh_from_db()
    assert question.type == "short_text"


def test_api_questions_update_if_match():
    """An outdated If-Match is refused when given."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form, title="Before")  # revision 1

    stale = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/",
        {"title": "After"},
        format="json",
        HTTP_IF_MATCH="0",
    )

    assert stale.status_code == 412
    question.refresh_from_db()
    assert question.title == "Before"
