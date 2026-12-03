"""Tests for short_text, long_text and email question types."""

import pytest

from core.questions import AnswerError, get_question_type

from .test_registry import q


def clean(type_, value, **kwargs):
    """Clean an answer for a question of the given type."""
    return get_question_type(type_).clean_answer(q("x", type_, **kwargs), value)


def code(type_, value, **kwargs):
    """Return the error code raised for an answer."""
    with pytest.raises(AnswerError) as excinfo:
        clean(type_, value, **kwargs)
    return excinfo.value.code


# short_text


def test_short_text_strips_and_returns():
    """Short text is trimmed."""
    assert clean("short_text", "  Paris ") == "Paris"


def test_short_text_blank_not_required_is_none():
    """An empty optional answer is not stored."""
    assert clean("short_text", "") is None
    assert clean("short_text", None) is None


def test_short_text_required():
    """An empty required answer is refused."""
    assert code("short_text", "", required=True) == "required"


@pytest.mark.parametrize("value", [12, ["a"], {"a": 1}, True])
def test_short_text_wrong_type(value):
    """Only strings are accepted."""
    assert code("short_text", value) == "invalid_type"


def test_short_text_too_long():
    """A hard cap protects storage."""
    assert code("short_text", "a" * 1001) == "too_long"


@pytest.mark.parametrize(
    "validation,value,expected",
    [
        ({"kind": "email"}, "a@example.org", None),
        ({"kind": "email"}, "not an email", "invalid_email"),
        ({"kind": "url"}, "https://example.org/x", None),
        ({"kind": "url"}, "javascript:alert(1)", "invalid_url"),
        ({"kind": "url"}, "example.org", "invalid_url"),
        ({"kind": "number"}, "12.5", None),
        ({"kind": "number"}, "-3", None),
        ({"kind": "number"}, "abc", "invalid_number"),
        ({"kind": "number"}, "NaN", "invalid_number"),
        ({"kind": "number"}, "Infinity", "invalid_number"),
        ({"kind": "number", "min": 0, "max": 10}, "10", None),
        ({"kind": "number", "min": 0, "max": 10}, "10.1", "out_of_range"),
        ({"kind": "number", "min": 0, "max": 10}, "-1", "out_of_range"),
        ({"kind": "length", "min": 2, "max": 4}, "abc", None),
        ({"kind": "length", "min": 2, "max": 4}, "a", "too_short"),
        ({"kind": "length", "min": 2, "max": 4}, "abcde", "too_long"),
    ],
)
def test_short_text_validation(validation, value, expected):
    """The validation rule applies to non-empty answers."""
    kwargs = {"validation": validation}
    if expected:
        assert code("short_text", value, **kwargs) == expected
    else:
        assert clean("short_text", value, **kwargs) == value


def test_short_text_validation_skipped_when_empty():
    """Optional answers left empty skip the rule."""
    assert clean("short_text", "", validation={"kind": "email"}) is None


def test_short_text_validation_models():
    """Validation rules are validated at authoring time."""
    short = get_question_type("short_text")

    assert short.clean_validation(None) is None
    assert short.clean_validation({"kind": "email"}) == {"kind": "email"}
    for bad in (
        {"kind": "regex", "pattern": "x"},
        {"kind": "length", "min": 5, "max": 2},
        {"kind": "number", "min": 5, "max": 2},
        {"kind": "email", "extra": 1},
        {"kind": "length", "max": 0},
    ):
        with pytest.raises(ValueError):
            short.clean_validation(bad)


# long_text


def test_long_text_config_max_length():
    """The author's max length applies."""
    assert clean("long_text", "abc", config={"max_length": 3}) == "abc"
    assert code("long_text", "abcd", config={"max_length": 3}) == "too_long"


def test_long_text_keeps_newlines():
    """Inner line breaks are preserved."""
    assert clean("long_text", "a\nb\n") == "a\nb"


def test_long_text_hard_cap():
    """The hard cap applies without config."""
    assert code("long_text", "a" * 10001) == "too_long"


def test_long_text_length_validation_only():
    """Paragraphs only support the length rule."""
    long_text = get_question_type("long_text")

    assert long_text.clean_validation({"kind": "length", "min": 3}) == {
        "kind": "length",
        "min": 3,
        "max": None,
    }
    with pytest.raises(ValueError):
        long_text.clean_validation({"kind": "email"})
    assert code("long_text", "ab", validation={"kind": "length", "min": 3}) == "too_short"


def test_long_text_config_rejects_bad_max_length():
    """The max length must be positive and bounded."""
    for bad in (0, 10001, "x"):
        with pytest.raises(ValueError):
            get_question_type("long_text").clean_config({"max_length": bad})


# email


def test_email_valid():
    """A valid address is kept, trimmed."""
    assert clean("email", " a@example.org ") == "a@example.org"


@pytest.mark.parametrize("value", ["a", "a@", "@example.org", "a b@example.org"])
def test_email_invalid(value):
    """Invalid addresses are refused."""
    assert code("email", value) == "invalid_email"


def test_email_has_no_validation_rules():
    """Email questions are already validated."""
    with pytest.raises(ValueError):
        get_question_type("email").clean_validation({"kind": "length", "max": 3})


# output


def test_text_output():
    """Text answers render and export as is; the aggregate samples them."""
    short = get_question_type("short_text")
    question = q("x", "short_text")

    assert short.render_text(question, "hello") == "hello"
    assert short.export_value(question, "hello") == "hello"
    assert short.aggregate(question, ["a", "b"]) == {"count": 2, "answers": ["a", "b"]}
    many = short.aggregate(question, [str(i) for i in range(80)])
    assert many["count"] == 80
    assert len(many["answers"]) == 50
