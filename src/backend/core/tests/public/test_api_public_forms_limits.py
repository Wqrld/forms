"""Test the size limits and the garbage handling of the public submission."""

import io
import json

from django.test import override_settings

import pytest

from core import factories, models
from core.api.serializers import has_nul
from core.parsers import LimitedJSONParser, PayloadTooLarge
from core.questions import QUESTION_TYPES
from core.tests.public.conftest import submit

pytestmark = pytest.mark.django_db

URL = "/api/v1.0/public/forms/{}/responses/"

GARBAGE = [
    [],
    {},
    [[]],
    [{}],
    [["a"]],
    {"a": "b"},
    {"option": []},
    {"option": {}},
    {"option": ["o1"]},
    {"options": {}},
    {"options": [[]]},
    {"options": [{}]},
    {"options": [1]},
    {"options": [None]},
    {"options": "o1"},
    {"other": []},
    {"other": {}},
    {"options": [], "other": ["x"]},
    {"unknown": 1},
    True,
    False,
    1.5,
    -1,
    10**30,
    "x" * 100000,
    "\u0000",
    ["a", "b"],
    [1, 2],
    {"a": {"b": {"c": [1, [2, [3]]]}}},
]


@pytest.fixture(name="all_types_form")
def all_types_form_fixture():
    """A published form with an optional question of every answerable type."""
    form = factories.FormFactory(response_reach="public")
    configs = {
        "single_choice": {"options": [{"id": "o1", "label": "A"}, {"id": "o2", "label": "B"}]},
        "dropdown": {"options": [{"id": "o1", "label": "A"}, {"id": "o2", "label": "B"}]},
        "multiple_choice": {"options": [{"id": "o1", "label": "A"}, {"id": "o2", "label": "B"}]},
        "linear_scale": {"min": 1, "max": 5},
    }
    form.question_ids = {}
    for key, question_type in QUESTION_TYPES.items():
        if question_type.answerable:
            question = factories.QuestionFactory(form=form, type=key, config=configs.get(key, {}))
            form.question_ids[key] = str(question.id)
    form.publish(form.creator)
    return form


@pytest.mark.parametrize("garbage", GARBAGE, ids=lambda value: repr(value)[:30])
@pytest.mark.parametrize("key", [key for key, qt in QUESTION_TYPES.items() if qt.answerable])
def test_api_public_forms_submit_garbage_answer_is_a_client_error(
    client, all_types_form, key, garbage
):
    """Whatever the JSON value of an answer, the type refuses it with a 400, never a 500."""
    answers = {all_types_form.question_ids[key]: garbage}

    response = submit(client, all_types_form, answers=answers)

    assert response.status_code in (201, 400)
    if response.status_code == 201 and key != "number":
        # Only blank answers are accepted as "not answered" (but some numbers are answers).
        assert models.Response.objects.get().answers == {}


@pytest.mark.parametrize("garbage", [[], {}, "x", 1, None, [[]], {"a": {}}])
def test_api_public_forms_submit_garbage_payload_fields(client, form, garbage):
    """The other fields of the payload are checked too."""
    for field in ("answers", "version", "hidden", "respondent_email", "send_copy", "hp_trap"):
        payload = {"version": 1, "answers": {form.name_id: "Ann"}, field: garbage}
        response = client.post(URL.format(form.slug), payload, format="json")
        assert response.status_code < 500, field


def test_api_public_forms_submit_too_many_answer_keys(client, form):
    """The answers cannot have more keys than a form may have questions."""
    answers = {str(index): "x" for index in range(301)}

    response = submit(client, form, answers=answers)

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "too_many_answers"


def test_api_public_forms_submit_deeply_nested_json_is_a_client_error(client, form):
    """A deeply nested value gives a 400, not a stack overflow."""
    nested = "x"
    for _ in range(5000):
        nested = [nested]
    body = '{"version": 1, "answers": {"' + form.name_id + '": ' + "[" * 5000 + "]" * 5000 + "}}"

    response = client.post(URL.format(form.slug), body, content_type="application/json")

    assert response.status_code == 400
    assert not form.responses.exists()


def test_has_nul_deeply_nested():
    """The NUL check does not recurse."""
    value = "\u0000"
    for _ in range(50000):
        value = [value]
    assert has_nul(value) is True
    assert has_nul({"a": [{"b": "ok"}], "c": {"d": ["\u0000"]}}) is True
    assert has_nul({"a": [{"b": "ok"}]}) is False
    assert has_nul({"k\u0000": 1}) is True


@override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=200)
def test_api_public_forms_submit_body_too_large(client, form):
    """A body over the limit is refused with a 413 before being parsed."""
    body = json.dumps({"version": 1, "answers": {form.name_id: "x" * 500}})

    response = client.post(URL.format(form.slug), body, content_type="application/json")

    assert response.status_code == 413
    assert not form.responses.exists()


@override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=200)
def test_api_public_forms_submit_body_under_the_limit(client, form):
    """A small body is fine."""
    assert submit(client, form).status_code == 201


def test_limited_json_parser_reads_at_most_the_limit():
    """Without a Content-Length, the stream is read one byte past the limit at most."""
    parser = LimitedJSONParser()
    with override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=10):
        assert parser.parse(io.BytesIO(b'{"a": 1}')) == {"a": 1}
        with pytest.raises(PayloadTooLarge):
            parser.parse(io.BytesIO(b'{"a": "' + b"x" * 100 + b'"}'))
