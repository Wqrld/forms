"""Tests for single_choice, multiple_choice and dropdown question types."""

import pytest

from core.questions import AnswerError, get_question_type

from .test_registry import q

OPTIONS = [
    {"id": "o1", "label": "Paris"},
    {"id": "o2", "label": "Lyon"},
    {"id": "o3", "label": "Nice"},
]


def question(type_, **config):
    """Build a choice question."""
    return q("x", type_, {"options": OPTIONS, **config}, required=config.pop("required", False))


def clean(type_, value, **config):
    """Clean an answer."""
    return get_question_type(type_).clean_answer(question(type_, **config), value)


def code(type_, value, **config):
    """Return the error code raised for an answer."""
    with pytest.raises(AnswerError) as excinfo:
        clean(type_, value, **config)
    return excinfo.value.code


# config


@pytest.mark.parametrize("key", ["single_choice", "multiple_choice", "dropdown"])
@pytest.mark.parametrize(
    "config",
    [
        {"options": [{"id": "a", "label": "A"}, {"id": "a", "label": "B"}]},
        {"options": [{"id": "", "label": "A"}]},
        {"options": [{"id": "a b", "label": "A"}]},
        {"options": [{"id": "a", "label": ""}]},
        {"options": [{"id": "a", "label": "A", "quota": 3}]},
        {"options": [{"id": f"o{i}", "label": "x"} for i in range(201)]},
    ],
)
def test_choice_config_invalid(key, config):
    """Option lists are validated."""
    with pytest.raises(ValueError):
        get_question_type(key).clean_config(config)


def test_choice_config_dropdown_has_no_other():
    """Dropdowns do not support the Other option."""
    with pytest.raises(ValueError):
        get_question_type("dropdown").clean_config({"options": OPTIONS, "allow_other": True})


def test_choice_config_multiple_bounds():
    """Selection bounds are consistent."""
    multiple = get_question_type("multiple_choice")

    assert multiple.clean_config({"options": OPTIONS, "min_selected": 1, "max_selected": 2})
    for bad in ({"min_selected": 3, "max_selected": 2}, {"max_selected": 4}, {"min_selected": 0}):
        with pytest.raises(ValueError):
            multiple.clean_config({"options": OPTIONS, **bad})


# single choice & dropdown


@pytest.mark.parametrize("key", ["single_choice", "dropdown"])
def test_single_choice_valid(key):
    """A known option id is accepted."""
    assert clean(key, {"option": "o2"}) == {"option": "o2"}


@pytest.mark.parametrize("key", ["single_choice", "dropdown"])
@pytest.mark.parametrize(
    "value,expected",
    [
        ({"option": "zz"}, "invalid_option"),
        ({"option": "o1", "other": "x"}, "invalid_type"),
        ("o1", "invalid_type"),
        ({"foo": "o1"}, "invalid_type"),
        ({"other": "free"}, "invalid_option"),
    ],
)
def test_single_choice_invalid(key, value, expected):
    """Unknown ids, wrong shapes and Other without allow_other are refused."""
    assert code(key, value) == expected


def test_single_choice_other():
    """Other is accepted when allowed, and trimmed."""
    assert clean("single_choice", {"other": " Lille "}, allow_other=True) == {"other": "Lille"}
    assert code("single_choice", {"other": "x" * 1001}, allow_other=True) == "too_long"
    assert code("single_choice", {"other": 3}, allow_other=True) == "invalid_type"


def test_single_choice_blank_other_counts_as_unanswered():
    """A blank Other does not satisfy a required question."""
    assert clean("single_choice", {"other": "  "}, allow_other=True) is None
    required = q("x", "single_choice", {"options": OPTIONS, "allow_other": True}, required=True)
    with pytest.raises(AnswerError) as excinfo:
        get_question_type("single_choice").clean_answer(required, {"other": " "})
    assert excinfo.value.code == "required"


def test_single_choice_output():
    """Rendering uses labels, falling back to ids for removed options."""
    single = get_question_type("single_choice")
    qn = question("single_choice", allow_other=True)

    assert single.render_text(qn, {"option": "o2"}) == "Lyon"
    assert single.render_text(qn, {"option": "gone"}) == "gone"
    assert single.render_text(qn, {"other": "Lille"}) == "Lille"
    assert single.export_value(qn, {"option": "o1"}) == "Paris"


def test_single_choice_aggregate():
    """Counts follow the configured order, with zeros, and list free-text answers."""
    single = get_question_type("single_choice")
    qn = question("single_choice", allow_other=True)

    result = single.aggregate(
        qn, [{"option": "o2"}, {"option": "o2"}, {"other": "Lille"}, {"option": "gone"}]
    )

    assert result == {
        "count": 4,
        "options": [
            {"id": "o1", "label": "Paris", "count": 0},
            {"id": "o2", "label": "Lyon", "count": 2},
            {"id": "o3", "label": "Nice", "count": 0},
        ],
        "other": ["Lille"],
    }


# multiple choice


def test_multiple_choice_valid_keeps_configured_order():
    """Selected ids are returned in the options order."""
    assert clean("multiple_choice", {"options": ["o3", "o1"]}) == {"options": ["o1", "o3"]}


def test_multiple_choice_with_other():
    """Other is accepted when allowed."""
    assert clean("multiple_choice", {"options": ["o1"], "other": " x "}, allow_other=True) == {
        "options": ["o1"],
        "other": "x",
    }
    assert clean("multiple_choice", {"other": "x"}, allow_other=True) == {
        "options": [],
        "other": "x",
    }
    assert code("multiple_choice", {"options": ["o1"], "other": "x"}) == "invalid_option"


@pytest.mark.parametrize(
    "value,expected",
    [
        ({"options": ["zz"]}, "invalid_option"),
        ({"options": ["o1", "o1"]}, "invalid_option"),
        ({"options": "o1"}, "invalid_type"),
        ({"options": ["o1"], "foo": 1}, "invalid_type"),
        (["o1"], "invalid_type"),
    ],
)
def test_multiple_choice_invalid(value, expected):
    """Bad ids, duplicates and shapes are refused."""
    assert code("multiple_choice", value) == expected


def test_multiple_choice_empty_selection():
    """No selection is no answer."""
    assert clean("multiple_choice", {"options": []}) is None
    assert clean("multiple_choice", {}) is None
    required = q("x", "multiple_choice", {"options": OPTIONS}, required=True)
    with pytest.raises(AnswerError) as excinfo:
        get_question_type("multiple_choice").clean_answer(required, {"options": []})
    assert excinfo.value.code == "required"


def test_multiple_choice_min_max_selected():
    """Selection bounds count the Other text too."""
    assert code("multiple_choice", {"options": ["o1"]}, min_selected=2) == "too_few_options"
    assert clean(
        "multiple_choice", {"options": ["o1"], "other": "x"}, min_selected=2, allow_other=True
    )
    assert (
        code("multiple_choice", {"options": ["o1", "o2", "o3"]}, max_selected=2)
        == "too_many_options"
    )
    assert clean("multiple_choice", {"options": ["o1", "o2"]}, max_selected=2)


def test_multiple_choice_output():
    """Rendering joins labels; exports use a semicolon; aggregates count each option."""
    multiple = get_question_type("multiple_choice")
    qn = question("multiple_choice", allow_other=True)
    value = {"options": ["o1", "o3"], "other": "Lille"}

    assert multiple.render_text(qn, value) == "Paris, Nice, Lille"
    assert multiple.export_value(qn, value) == "Paris; Nice; Lille"
    assert multiple.aggregate(qn, [value, {"options": ["o1"]}]) == {
        "count": 2,
        "options": [
            {"id": "o1", "label": "Paris", "count": 2},
            {"id": "o2", "label": "Lyon", "count": 0},
            {"id": "o3", "label": "Nice", "count": 1},
        ],
        "other": ["Lille"],
    }
