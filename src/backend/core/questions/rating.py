"""The rating question type."""

from django.utils.translation import gettext_lazy as _

from pydantic import Field

from .base import AnswerError, QuestionType, StrictModel


class RatingConfig(StrictModel):
    """Config of a rating: from 1 to `max` stars."""

    max: int = Field(default=5, ge=3, le=10)


class Rating(QuestionType):
    """Rate with 1 to `max` stars, stored as an integer."""

    key = "rating"
    label = _("Rating")
    config_model = RatingConfig

    def parse_answer(self, question, value):
        config = self.config_of(question)
        if isinstance(value, bool) or not isinstance(value, int):
            raise AnswerError("invalid_type")
        if not 1 <= value <= config.max:
            raise AnswerError("out_of_range")
        return value

    def render_text(self, question, value):
        return f"{value}/{self.config_of(question).max}"

    def export_value(self, question, value):
        return value

    def aggregate(self, question, values):
        distribution = {str(step): 0 for step in range(1, self.config_of(question).max + 1)}
        for value in values:
            distribution[str(value)] = distribution.get(str(value), 0) + 1
        return {
            "count": len(values),
            "average": round(sum(values) / len(values), 2) if values else None,
            "distribution": distribution,
        }
