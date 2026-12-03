"""The linear_scale question type."""

from typing import Literal

from django.utils.translation import gettext_lazy as _

from pydantic import Field, model_validator

from .base import AnswerError, QuestionType, StrictModel


class LinearScaleConfig(StrictModel):
    """Config of a linear scale: a row of integers from `min` to `max`."""

    min: Literal[0, 1] = 1
    max: int = Field(default=5, ge=2, le=10)
    min_label: str = Field(default="", max_length=100)
    max_label: str = Field(default="", max_length=100)

    @model_validator(mode="after")
    def check_bounds(self):
        """Ensure there are at least two steps."""
        if self.max <= self.min:
            raise ValueError("max must be greater than min")
        return self


class LinearScale(QuestionType):
    """Pick an integer on a scale."""

    key = "linear_scale"
    label = _("Linear scale")
    config_model = LinearScaleConfig

    def parse_answer(self, question, value):
        config = self.config_of(question)
        if isinstance(value, bool) or not isinstance(value, int):
            raise AnswerError("invalid_type")
        if not config.min <= value <= config.max:
            raise AnswerError("out_of_range")
        return value

    def export_value(self, question, value):
        return value

    def aggregate(self, question, values):
        config = self.config_of(question)
        distribution = {str(step): 0 for step in range(config.min, config.max + 1)}
        for value in values:
            distribution[str(value)] = distribution.get(str(value), 0) + 1
        return {
            "count": len(values),
            "average": round(sum(values) / len(values), 2) if values else None,
            "distribution": distribution,
        }
