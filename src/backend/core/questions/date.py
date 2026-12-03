"""The date question type."""

from datetime import date

from django.utils.translation import gettext_lazy as _

from .base import AnswerError, QuestionType


class Date(QuestionType):
    """A calendar date, stored as an ISO 8601 string (`YYYY-MM-DD`)."""

    key = "date"
    label = _("Date")

    def parse_answer(self, question, value):
        if not isinstance(value, str):
            raise AnswerError("invalid_type")
        try:
            return date.fromisoformat(value.strip()).isoformat()
        except ValueError as err:
            raise AnswerError("invalid_date") from err
