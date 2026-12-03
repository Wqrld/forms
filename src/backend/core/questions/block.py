"""The text_block pseudo question type: static text, no answer."""

from django.utils.translation import gettext_lazy as _

from .base import AnswerError, QuestionType


class TextBlock(QuestionType):
    """A title and description shown between questions. It collects no answer."""

    key = "text_block"
    label = _("Title and description")
    answerable = False

    def parse_answer(self, question, value):
        raise AnswerError("not_answerable")
