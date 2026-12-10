"""Tests for the number, rating and time question types."""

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


# number


def test_number_config_defaults_and_invalid():
    """The default config has no constraint; bad bounds are refused."""
    number = get_question_type("number")
    assert number.clean_config({}) == {"min": None, "max": None, "step": None, "decimals": None}
    for config in ({"min": 5, "max": 1}, {"step": 0}, {"decimals": 11}, {"foo": 1}):
        with pytest.raises(ValueError):
            number.clean_config(config)


@pytest.mark.parametrize(
    "value,expected", [(3, 3), (3.0, 3), (-2.5, -2.5), (0, 0), (1e3, 1000), (0.1, 0.1)]
)
def test_number_valid(value, expected):
    """Numbers are kept; whole floats become integers; zero is an answer."""
    assert clean("number", value, required=True) == expected


@pytest.mark.parametrize(
    "value,expected",
    [
        ("3", "invalid_type"),
        (True, "invalid_type"),
        ([1], "invalid_type"),
        ({"a": 1}, "invalid_type"),
        (float("inf"), "invalid_number"),
        (float("nan"), "invalid_number"),
        (1e16, "invalid_number"),
    ],
)
def test_number_invalid(value, expected):
    """Strings, booleans, containers and non finite numbers are refused."""
    assert code("number", value) == expected


def test_number_bounds_decimals_and_step():
    """Bounds are inclusive; decimals and step are checked exactly."""
    config = {"min": 1, "max": 10, "decimals": 1, "step": 0.5}
    assert clean("number", 1, config) == 1
    assert clean("number", 10, config) == 10
    assert clean("number", 2.5, config) == 2.5
    assert code("number", 0.5, config) == "out_of_range"
    assert code("number", 10.5, config) == "out_of_range"
    assert code("number", 2.25, config) == "too_many_decimals"
    assert code("number", 2.3, config) == "invalid_step"
    assert code("number", 1.5, {"decimals": 0}) == "too_many_decimals"
    # The step starts at the minimum.
    assert clean("number", 3, {"min": 1, "step": 2}) == 3
    assert code("number", 2, {"min": 1, "step": 2}) == "invalid_step"
    assert clean("number", 0.3, {"step": 0.1}) == 0.3


def test_number_output():
    """Exports keep numbers; the aggregate gives sum, mean, min, max and a histogram."""
    number = get_question_type("number")
    question = q("x", "number")

    assert number.export_value(question, 2.5) == 2.5
    assert number.aggregate(question, [1, 2, 2, 4.5]) == {
        "count": 4,
        "sum": 9.5,
        "average": 2.38,
        "min": 1,
        "max": 4.5,
        "bins": [
            {"from": 1, "to": 1, "count": 1},
            {"from": 2, "to": 2, "count": 2},
            {"from": 4.5, "to": 4.5, "count": 1},
        ],
    }
    assert number.aggregate(question, [0.1, 0.2])["sum"] == 0.3
    assert number.aggregate(question, [])["average"] is None


def test_number_aggregate_bins_many_values():
    """Many distinct values are grouped in ten equal-width bins that hold every value."""
    bins = get_question_type("number").aggregate(q("x", "number"), list(range(101)))["bins"]

    assert len(bins) == 10
    assert (bins[0]["from"], bins[-1]["to"]) == (0, 100)
    assert sum(b["count"] for b in bins) == 101


# rating


def test_rating_config():
    """The default is 5 stars, between 3 and 10."""
    rating = get_question_type("rating")
    assert rating.clean_config({}) == {"max": 5}
    for config in ({"max": 2}, {"max": 11}, {"icon": "heart"}):
        with pytest.raises(ValueError):
            rating.clean_config(config)


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, "out_of_range"),
        (6, "out_of_range"),
        ("3", "invalid_type"),
        (3.0, "invalid_type"),
        (True, "invalid_type"),
    ],
)
def test_rating_invalid(value, expected):
    """Only integers from 1 to max are accepted."""
    assert code("rating", value) == expected


def test_rating_valid_and_output():
    """Both ends are valid; the aggregate has a distribution from 1 to max."""
    rating = get_question_type("rating")
    question = q("x", "rating", {"max": 3})

    assert clean("rating", 1) == 1
    assert clean("rating", 5, required=True) == 5
    assert rating.render_text(question, 2) == "2/3"
    assert rating.export_value(question, 2) == 2
    assert rating.aggregate(question, [1, 3, 3]) == {
        "count": 3,
        "average": 2.33,
        "distribution": {"1": 1, "2": 0, "3": 2},
    }
    assert rating.aggregate(question, [])["average"] is None


# time


def test_time_config():
    """Bounds are optional `HH:MM` strings, in order."""
    time = get_question_type("time")
    assert time.clean_config({}) == {"min": None, "max": None}
    assert time.clean_config({"min": "08:00", "max": "18:30"}) == {"min": "08:00", "max": "18:30"}
    for config in ({"min": "8:00"}, {"min": "18:00", "max": "08:00"}, {"max": "24:00"}):
        with pytest.raises(ValueError):
            time.clean_config(config)


def test_time_valid():
    """24-hour times are accepted and trimmed."""
    assert clean("time", " 09:05 ") == "09:05"
    assert clean("time", "00:00") == "00:00"
    assert clean("time", "23:59") == "23:59"


@pytest.mark.parametrize(
    "value", ["24:00", "12:60", "9:05", "09:05:30", "noon", "12h30", "12:30pm"]
)
def test_time_invalid(value):
    """Anything but `HH:MM` is refused."""
    assert code("time", value) == "invalid_time"


@pytest.mark.parametrize("value", [930, True, ["09:30"]])
def test_time_wrong_type(value):
    """Only strings are accepted."""
    assert code("time", value) == "invalid_type"


def test_time_range_and_output():
    """The range is inclusive; the aggregate lists the most frequent times first."""
    time = get_question_type("time")
    config = {"min": "08:00", "max": "18:00"}

    assert clean("time", "08:00", config) == "08:00"
    assert clean("time", "18:00", config) == "18:00"
    assert code("time", "07:59", config) == "out_of_range"
    assert code("time", "18:01", config) == "out_of_range"
    question = q("x", "time")
    assert time.export_value(question, "09:30") == "09:30"
    assert time.aggregate(question, ["10:00", "09:30", "10:00", "08:00"]) == {
        "count": 4,
        "times": [
            {"value": "10:00", "count": 2},
            {"value": "08:00", "count": 1},
            {"value": "09:30", "count": 1},
        ],
    }
