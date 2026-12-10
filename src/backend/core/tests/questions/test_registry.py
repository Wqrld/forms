"""Tests for the question type registry and `clean_answers`."""

import pytest

from core.questions import (
    QUESTION_TYPES,
    AnswerError,
    AnswersValidationError,
    clean_answers,
    get_question_type,
    question_type_choices,
)

P1_TYPES = [
    "short_text",
    "long_text",
    "single_choice",
    "multiple_choice",
    "dropdown",
    "linear_scale",
    "date",
    "email",
    "number",
    "rating",
    "time",
    "text_block",
]


def q(qid, type_, config=None, required=False, validation=None):
    """Build a serialised question."""
    return {
        "id": qid,
        "type": type_,
        "title": qid,
        "required": required,
        "config": config or {},
        "validation": validation,
    }


def test_registry_has_p1_types():
    """Exactly the P1 types are registered, each under its own key."""
    assert list(QUESTION_TYPES) == P1_TYPES
    assert all(t.key == key for key, t in QUESTION_TYPES.items())
    assert [key for key, _label in question_type_choices()] == P1_TYPES


def test_registry_unknown_type():
    """Unknown keys raise KeyError."""
    with pytest.raises(KeyError):
        get_question_type("hologram")


def test_registry_only_text_block_is_not_answerable():
    """text_block collects no answer."""
    assert [k for k, t in QUESTION_TYPES.items() if not t.answerable] == ["text_block"]


@pytest.mark.parametrize(
    "key", [k for k in P1_TYPES if k not in ("single_choice", "multiple_choice", "dropdown")]
)
def test_registry_default_config_valid(key):
    """Types without mandatory options accept an empty config."""
    assert isinstance(get_question_type(key).clean_config({}), dict)


@pytest.mark.parametrize("key", ["single_choice", "multiple_choice", "dropdown"])
def test_registry_choice_types_require_options(key):
    """Choice types need at least one option."""
    with pytest.raises(ValueError):
        get_question_type(key).clean_config({})


def test_clean_answers_valid():
    """Valid answers are normalised, blank ones dropped, unknown keys ignored."""
    questions = [
        q("a", "short_text"),
        q("b", "email"),
        q("c", "linear_scale", {"max": 5}),
        q("d", "text_block"),
        q("e", "long_text"),
    ]

    cleaned = clean_answers(
        questions,
        {"a": "  hello ", "b": "a@example.org", "c": 3, "d": "ignored", "e": "", "zzz": 1},
    )

    assert cleaned == {"a": "hello", "b": "a@example.org", "c": 3}


def test_clean_answers_collects_all_errors():
    """Every invalid question is reported with its code."""
    questions = [
        q("a", "short_text", required=True),
        q("b", "email"),
        q("c", "linear_scale", {"max": 5}),
        q("d", "date"),
    ]

    with pytest.raises(AnswersValidationError) as excinfo:
        clean_answers(questions, {"b": "nope", "c": 9, "d": "2026-13-45"})

    assert excinfo.value.errors == {
        "a": "required",
        "b": "invalid_email",
        "c": "out_of_range",
        "d": "invalid_date",
    }


def test_clean_answers_required_blank_after_normalisation():
    """A whitespace only answer does not satisfy a required question."""
    with pytest.raises(AnswersValidationError) as excinfo:
        clean_answers([q("a", "short_text", required=True)], {"a": "   "})

    assert excinfo.value.errors == {"a": "required"}


def test_clean_answers_not_answerable_question_rejects_direct_answer():
    """text_block refuses answers when asked directly."""
    with pytest.raises(AnswerError) as excinfo:
        get_question_type("text_block").clean_answer(q("d", "text_block"), "x")

    assert excinfo.value.code == "not_answerable"
