"""Tests for linear_scale, date and text_block question types."""

import pytest

from core.questions import AnswerError, get_question_type

from .test_registry import q


def clean(type_, value, config=None, required=False):
    """Clean an answer."""
    return get_question_type(type_).clean_answer(q("x", type_, config, required), value)


def code(type_, value, config=None, required=False):
    """Return the error code raised for an answer."""
    with pytest.raises(AnswerError) as excinfo:
        clean(type_, value, config, required)
    return excinfo.value.code


# linear_scale


def test_linear_scale_config_defaults():
    """The default scale is 1 to 5."""
    assert get_question_type("linear_scale").clean_config({}) == {
        "min": 1,
        "max": 5,
        "min_label": "",
        "max_label": "",
    }


@pytest.mark.parametrize(
    "config", [{"min": 2}, {"max": 1}, {"max": 11}, {"min": 1, "max": 1}, {"min": 0, "max": 0}]
)
def test_linear_scale_config_invalid(config):
    """Bounds are 0 or 1 to at most 10."""
    with pytest.raises(ValueError):
        get_question_type("linear_scale").clean_config(config)


def test_linear_scale_valid_bounds_inclusive():
    """Both ends of the scale are valid, including 0."""
    config = {"min": 0, "max": 10}

    assert clean("linear_scale", 0, config) == 0
    assert clean("linear_scale", 10, config) == 10


def test_linear_scale_zero_is_an_answer():
    """0 is a real answer, not "empty", even when required."""
    assert clean("linear_scale", 0, {"min": 0, "max": 5}, required=True) == 0


@pytest.mark.parametrize(
    "value,expected",
    [
        (6, "out_of_range"),
        (0, "out_of_range"),
        ("3", "invalid_type"),
        (3.0, "invalid_type"),
        (True, "invalid_type"),
    ],
)
def test_linear_scale_invalid(value, expected):
    """Out of range values and non integers are refused."""
    assert code("linear_scale", value, {"min": 1, "max": 5}) == expected


def test_linear_scale_output():
    """Exports keep numbers; the aggregate gives a distribution and an average."""
    scale = get_question_type("linear_scale")
    question = q("x", "linear_scale", {"min": 1, "max": 3})

    assert scale.render_text(question, 2) == "2"
    assert scale.export_value(question, 2) == 2
    assert scale.aggregate(question, [1, 3, 3]) == {
        "count": 3,
        "average": 2.33,
        "distribution": {"1": 1, "2": 0, "3": 2},
    }
    assert scale.aggregate(question, [])["average"] is None


# date


def test_date_valid():
    """ISO dates are accepted."""
    assert clean("date", " 2026-11-08 ") == "2026-11-08"


@pytest.mark.parametrize("value", ["2026-02-30", "08/11/2026", "tomorrow", "2026-13-01"])
def test_date_invalid(value):
    """Non ISO and impossible dates are refused."""
    assert code("date", value) == "invalid_date"


def test_date_wrong_type():
    """Only strings are accepted."""
    assert code("date", 20261108) == "invalid_type"


# text_block


def test_text_block_has_no_answer_or_validation():
    """A text block has an empty config and no validation."""
    block = get_question_type("text_block")

    assert block.clean_config({}) == {}
    with pytest.raises(ValueError):
        block.clean_config({"foo": 1})
    with pytest.raises(ValueError):
        block.clean_validation({"kind": "email"})
