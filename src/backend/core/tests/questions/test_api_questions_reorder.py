"""Test the reordering of questions in the draft of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


def _form_with_questions():
    form = factories.FormFactory()
    questions = [factories.QuestionFactory(form=form, position=i) for i in range(3)]
    return form, questions


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_reorder_matrix(actor):
    """Editors, administrators and owners can reorder questions."""
    form, questions = _form_with_questions()
    client = get_client(actor, form)
    order = [str(q.id) for q in reversed(questions)]

    response = client.post(
        f"/api/v1.0/forms/{form.id}/questions/reorder/", {"order": order}, format="json"
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    expected = order if actor in CAN_UPDATE else [str(q.id) for q in questions]
    assert [str(pk) for pk in form.questions.values_list("pk", flat=True)] == expected


def test_api_questions_reorder_returns_the_revision():
    """A reorder bumps the draft revision, once."""
    form, questions = _form_with_questions()
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="editor")
    form.refresh_from_db()
    revision = form.draft_revision
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(
        f"/api/v1.0/forms/{form.id}/questions/reorder/",
        {"order": [str(questions[1].id), str(questions[2].id), str(questions[0].id)]},
        format="json",
    )

    assert response.status_code == 200
    assert response.json() == {"draft_revision": revision + 1}
    form.refresh_from_db()
    assert form.has_unpublished_changes is True


@pytest.mark.parametrize("drop", ["missing", "unknown", "duplicate", "not_an_id"])
def test_api_questions_reorder_invalid(drop):
    """The order must list every question of the form once."""
    form, questions = _form_with_questions()
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="editor")
    ids = [str(q.id) for q in questions]
    order = {
        "missing": ids[:2],
        "unknown": [*ids[:2], str(factories.QuestionFactory().id)],
        "duplicate": [*ids[:2], ids[0]],
        "not_an_id": [*ids[:2], "nope"],
    }[drop]
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(
        f"/api/v1.0/forms/{form.id}/questions/reorder/", {"order": order}, format="json"
    )

    assert response.status_code == 400
    assert [str(pk) for pk in form.questions.values_list("pk", flat=True)] == ids
