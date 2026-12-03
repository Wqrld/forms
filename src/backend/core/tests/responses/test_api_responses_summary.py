"""Test the summary of the responses of the forms API."""

import pytest

from core import factories
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_summary_matrix(actor, form):
    """Only the users with an explicit access can read the summary."""
    client = get_client(actor, form)

    response = client.get(f"/api/v1.0/forms/{form.id}/responses/summary/")

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)


def test_api_responses_summary_aggregates(form):
    """Every question is aggregated by its type."""
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/summary/").json()

    assert content["response_count"] == 2
    name, scale = content["questions"]
    assert name == {
        "id": form.name_id,
        "type": "short_text",
        "title": "Name",
        "count": 2,
        "answers": ["Ann", "Bob"],
    }
    assert scale["type"] == "linear_scale"
    assert scale["average"] == 3.0
    assert scale["distribution"] == {"1": 0, "2": 1, "3": 0, "4": 1, "5": 0}


def test_api_responses_summary_without_responses():
    """A form without responses has an empty summary."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form, type="linear_scale", config={"min": 1, "max": 3})
    form.publish(form.creator)
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/summary/").json()

    assert content["response_count"] == 0
    assert content["questions"][0]["average"] is None


def test_api_responses_summary_across_versions(form):
    """Deleted questions stay in the summary, marked; changed types ignore the old answers."""
    form.questions.filter(id=form.name_id).delete()
    form.questions.filter(id=form.scale_id).update(type="short_text", config={})
    form.mark_draft_changed()
    form.publish(form.creator)
    client = get_client("owner", form)

    content = client.get(f"/api/v1.0/forms/{form.id}/responses/summary/").json()

    scale, name = content["questions"]
    assert scale["type"] == "short_text"
    assert scale["count"] == 0  # the answers were scales
    assert name["title"] == "Name (deleted)"
    assert name["count"] == 2
