"""Test the text answers of a question in the forms API."""

import pytest

from core import factories
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


def url(form, question_id):
    """URL of the text answers of a question."""
    return f"/api/v1.0/forms/{form.id}/responses/summary/{question_id}/texts/"


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_texts_matrix(actor, form):
    """Only the users with an explicit access can read the text answers."""
    client = get_client(actor, form)

    response = client.get(url(form, form.name_id))

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES)


def test_api_responses_texts_newest_first(form):
    """Every text answer is listed, the newest first, with the response it belongs to."""
    client = get_client("owner", form)

    content = client.get(url(form, form.name_id)).json()

    assert content["count"] == 2
    assert [(row["number"], row["text"]) for row in content["results"]] == [
        (2, "Bob"),
        (1, "Ann"),
    ]
    assert set(content["results"][0]) == {"id", "number", "submitted_at", "text"}


def test_api_responses_texts_beyond_the_summary_sample(form):
    """The list is paginated and goes past the sample of the summary."""
    for number in range(3, 33):
        factories.ResponseFactory(
            form=form,
            form_version=form.current_version,
            number=number,
            answers={form.name_id: f"Person {number}"},
        )
    client = get_client("owner", form)

    content = client.get(url(form, form.name_id), {"page_size": 10, "page": 2}).json()

    assert content["count"] == 32
    assert len(content["results"]) == 10
    assert content["results"][0]["number"] == 22


def test_api_responses_texts_skips_unanswered(form):
    """Responses that left the question blank are not listed."""
    factories.ResponseFactory(
        form=form, form_version=form.current_version, number=3, answers={form.scale_id: 3}
    )
    client = get_client("owner", form)

    assert client.get(url(form, form.name_id)).json()["count"] == 2


def test_api_responses_texts_search(form):
    """The `q` parameter filters the answers, ignoring the case."""
    client = get_client("owner", form)

    content = client.get(url(form, form.name_id), {"q": "an"}).json()

    assert [row["text"] for row in content["results"]] == ["Ann"]
    assert client.get(url(form, form.name_id), {"q": "zzz"}).json()["count"] == 0


def test_api_responses_texts_not_a_text_question(form):
    """The answers of a question that is not text are not listed."""
    client = get_client("owner", form)

    response = client.get(url(form, form.scale_id))

    assert response.status_code == 400


def test_api_responses_texts_unknown_question(form):
    """An unknown question, or one of another form, is not found."""
    other = factories.QuestionFactory()
    client = get_client("owner", form)

    assert client.get(url(form, "nope")).status_code == 404
    assert client.get(url(form, other.id)).status_code == 404


def test_api_responses_texts_deleted_form(form):
    """The answers of a trashed form are not listed."""
    client = get_client("owner", form)
    form.soft_delete()

    assert client.get(url(form, form.name_id)).status_code == 403
