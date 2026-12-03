"""Test the creation of questions in the draft of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


def _url(form):
    return f"/api/v1.0/forms/{form.id}/questions/"


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_create_matrix(actor):
    """Editors, administrators and owners can add questions."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(_url(form), {"type": "short_text", "title": "Name"}, format="json")

    assert response.status_code == expected_status(actor, CAN_UPDATE, 201)
    assert form.questions.exists() is (actor in CAN_UPDATE)


def _editor_client(form):
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="editor")
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_api_questions_create_appends_and_returns_the_revision():
    """By default a question is added last, and the new draft revision is returned."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form, position=0)
    client = _editor_client(form)

    response = client.post(
        _url(form),
        {"type": "long_text", "title": "Why?", "description": "Explain", "required": True},
        format="json",
    )

    assert response.status_code == 201
    form.refresh_from_db()
    content = response.json()
    assert content["position"] == 1
    assert content["type"] == "long_text"
    assert content["required"] is True
    assert content["draft_revision"] == form.draft_revision
    assert form.has_unpublished_changes is True
    assert models.Question.objects.get(pk=content["id"]).title == "Why?"


def test_api_questions_create_at_position():
    """A question inserted at a position shifts the following ones."""
    form = factories.FormFactory()
    first = factories.QuestionFactory(form=form, position=0)
    second = factories.QuestionFactory(form=form, position=1)
    client = _editor_client(form)

    response = client.post(
        _url(form), {"type": "short_text", "title": "New", "position": 1}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["position"] == 1
    assert list(form.questions.values_list("pk", "position")) == [
        (first.pk, 0),
        (models.Question.objects.get(pk=response.json()["id"]).pk, 1),
        (second.pk, 2),
    ]


def test_api_questions_create_position_beyond_the_end():
    """A position past the last question appends."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form, position=0)
    client = _editor_client(form)

    response = client.post(
        _url(form), {"type": "short_text", "title": "New", "position": 99}, format="json"
    )

    assert response.json()["position"] == 1


def test_api_questions_create_validates_config_with_the_registry():
    """The config is checked and normalised by the question type."""
    form = factories.FormFactory()
    client = _editor_client(form)

    response = client.post(
        _url(form),
        {"type": "linear_scale", "title": "Rate", "config": {"max": 7}},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["config"] == {"min": 1, "max": 7, "min_label": "", "max_label": ""}


@pytest.mark.parametrize(
    "payload,attr",
    [
        ({"type": "hologram"}, "type"),
        ({"type": "single_choice", "config": {"options": []}}, "config"),
        ({"type": "short_text", "config": {"foo": 1}}, "config"),
        ({"type": "email", "validation": {"kind": "number"}}, "validation"),
        ({"type": "short_text", "position": -1}, "position"),
        ({"title": "No type"}, "type"),
    ],
)
def test_api_questions_create_invalid(payload, attr):
    """Invalid questions are refused and leave the draft untouched."""
    form = factories.FormFactory()
    client = _editor_client(form)

    response = client.post(_url(form), payload, format="json")

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == attr
    form.refresh_from_db()
    assert not form.questions.exists()
    assert form.draft_revision == 0


def test_api_questions_create_limit(settings):
    """A form cannot have more questions than the configured maximum."""
    settings.FORMS_MAX_QUESTIONS = 1
    form = factories.FormFactory()
    factories.QuestionFactory(form=form)
    client = _editor_client(form)

    response = client.post(_url(form), {"type": "short_text"}, format="json")

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "form_max_questions"
    assert form.questions.count() == 1


def test_api_questions_create_if_match():
    """An outdated If-Match is refused when given."""
    form = factories.FormFactory(draft_revision=3)
    client = _editor_client(form)

    stale = client.post(_url(form), {"type": "short_text"}, format="json", HTTP_IF_MATCH="2")
    fresh = client.post(_url(form), {"type": "short_text"}, format="json", HTTP_IF_MATCH="3")

    assert stale.status_code == 412
    assert fresh.status_code == 201
    assert form.questions.count() == 1


def test_api_questions_create_trashed_form():
    """The questions of a trashed form cannot be edited."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(_url(form), {"type": "short_text"}, format="json")

    assert response.status_code == 403
