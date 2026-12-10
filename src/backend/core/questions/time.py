"""The time question type."""

import re
from collections import Counter

from django.utils.translation import gettext_lazy as _

from pydantic import Field, model_validator

from .base import AGGREGATE_SAMPLE_SIZE, AnswerError, QuestionType, StrictModel

TIME_PATTERN = r"([01]\d|2[0-3]):[0-5]\d"
TIME_RE = re.compile(TIME_PATTERN)


class TimeConfig(StrictModel):
    """Config of a time question: an optional earliest and latest time (`HH:MM`)."""

    min: str | None = Field(default=None, pattern=f"^{TIME_PATTERN}$")
    max: str | None = Field(default=None, pattern=f"^{TIME_PATTERN}$")

    @model_validator(mode="after")
    def check_bounds(self):
        """Ensure min <= max (`HH:MM` strings sort like times)."""
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must be earlier than or equal to max")
        return self


class Time(QuestionType):
    """A time of day, stored as a 24-hour `HH:MM` string."""

    key = "time"
    label = _("Time")
    config_model = TimeConfig

    def parse_answer(self, question, value):
        config = self.config_of(question)
        if not isinstance(value, str):
            raise AnswerError("invalid_type")
        value = value.strip()
        if not TIME_RE.fullmatch(value):
            raise AnswerError("invalid_time")
        if (config.min and value < config.min) or (config.max and value > config.max):
            raise AnswerError("out_of_range")
        return value

    def aggregate(self, question, values):
        counts = Counter(values).most_common()
        counts.sort(key=lambda item: (-item[1], item[0]))
        return {
            "count": len(values),
            "times": [
                {"value": value, "count": count} for value, count in counts[:AGGREGATE_SAMPLE_SIZE]
            ],
        }
