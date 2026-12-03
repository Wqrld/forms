"""Test the deletion of questions in the draft of a form."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_destroy_matrix(actor):
    """Editors, administrators and owners can delete questions."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form)
    client = get_client(actor, form)

    response = client.delete(f"/api/v1.0/forms/{form.id}/questions/{question.id}/")

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    assert models.Question.objects.filter(pk=question.pk).exists() is (actor not in CAN_UPDATE)


def test_api_questions_destroy_closes_the_gap_and_returns_the_revision():
    """The following questions move up, and the new draft revision is returned."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    first = factories.QuestionFactory(form=form, position=0)
    middle = factories.QuestionFactory(form=form, position=1)
    last = factories.QuestionFactory(form=form, position=2)
    form.refresh_from_db()
    revision = form.draft_revision
    client = APIClient()
    client.force_authenticate(user)

    response = client.delete(f"/api/v1.0/forms/{form.id}/questions/{middle.id}/")

    assert response.status_code == 200
    assert response.json() == {"draft_revision": revision + 1}
    assert list(form.questions.values_list("pk", "position")) == [(first.pk, 0), (last.pk, 1)]
