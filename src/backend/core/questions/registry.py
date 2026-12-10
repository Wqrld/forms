"""The question type registry: the single entry point to everything type specific."""

from .base import AnswerError, AnswersValidationError, QuestionType
from .block import TextBlock
from .choice import Dropdown, MultipleChoice, SingleChoice
from .date import Date
from .number import Number
from .rating import Rating
from .scale import LinearScale
from .text import Email, LongText, ShortText
from .time import Time

QUESTION_TYPES: dict[str, QuestionType] = {
    question_type.key: question_type
    for question_type in (
        ShortText(),
        LongText(),
        SingleChoice(),
        MultipleChoice(),
        Dropdown(),
        LinearScale(),
        Date(),
        Email(),
        Number(),
        Rating(),
        Time(),
        TextBlock(),
    )
}


def get_question_type(key) -> QuestionType:
    """Return the registered type for a key. Raise KeyError if unknown."""
    return QUESTION_TYPES[key]


def question_type_choices():
    """Django choices of the registered types."""
    return [(key, question_type.label) for key, question_type in QUESTION_TYPES.items()]


def clean_answers(questions, answers):
    """
    Validate the `answers` of a submission ({question id: raw value}) against the serialised
    `questions` of a form version. Return the normalised answers, without unanswered questions
    and without keys that match no answerable question.
    Raise AnswersValidationError with the error code of every invalid question.
    """
    cleaned, errors = {}, {}
    for question in questions:
        question_type = get_question_type(question["type"])
        if not question_type.answerable:
            continue
        try:
            value = question_type.clean_answer(question, answers.get(question["id"]))
        except AnswerError as err:
            errors[question["id"]] = err.code
        else:
            if value is not None:
                cleaned[question["id"]] = value
    if errors:
        raise AnswersValidationError(errors)
    return cleaned
