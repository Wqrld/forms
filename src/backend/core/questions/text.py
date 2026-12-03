"""Text based question types: short_text, long_text and email."""

from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator, validate_email
from django.utils.translation import gettext_lazy as _

from pydantic import Field, model_validator

from .base import AnswerError, QuestionType, StrictModel, clean_text

SHORT_TEXT_MAX_LENGTH = 1000
LONG_TEXT_MAX_LENGTH = 10000


class LengthValidation(StrictModel):
    """Bounds on the number of characters."""

    kind: Literal["length"]
    min: int | None = Field(default=None, ge=0, le=LONG_TEXT_MAX_LENGTH)
    max: int | None = Field(default=None, ge=1, le=LONG_TEXT_MAX_LENGTH)

    @model_validator(mode="after")
    def check_bounds(self):
        """Ensure min <= max."""
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must be lower than or equal to max")
        return self


class EmailValidation(StrictModel):
    """The answer must be an email address."""

    kind: Literal["email"]


class UrlValidation(StrictModel):
    """The answer must be an http(s) URL."""

    kind: Literal["url"]


class NumberValidation(StrictModel):
    """The answer must be a number within optional bounds."""

    kind: Literal["number"]
    min: float | None = None
    max: float | None = None

    @model_validator(mode="after")
    def check_bounds(self):
        """Ensure min <= max."""
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must be lower than or equal to max")
        return self


def check_email(value):
    """Raise AnswerError if the value is not an email address."""
    try:
        validate_email(value)
    except DjangoValidationError as err:
        raise AnswerError("invalid_email") from err


def check_url(value):
    """Raise AnswerError if the value is not an http(s) URL."""
    try:
        URLValidator(schemes=["http", "https"])(value)
    except DjangoValidationError as err:
        raise AnswerError("invalid_url") from err


def check_number(value, rule):
    """Raise AnswerError if the value is not a finite number within the rule's bounds."""
    try:
        number = Decimal(value)
    except InvalidOperation as err:
        raise AnswerError("invalid_number") from err
    if not number.is_finite():
        raise AnswerError("invalid_number")
    if (rule.min is not None and number < Decimal(rule.min)) or (
        rule.max is not None and number > Decimal(rule.max)
    ):
        raise AnswerError("out_of_range")


def check_length(value, rule):
    """Raise AnswerError if the value length is out of the rule's bounds."""
    if rule.min is not None and len(value) < rule.min:
        raise AnswerError("too_short")
    if rule.max is not None and len(value) > rule.max:
        raise AnswerError("too_long")


class ShortText(QuestionType):
    """Single-line text with an optional validation rule."""

    key = "short_text"
    label = _("Short answer")
    validation_type = Annotated[
        LengthValidation | EmailValidation | UrlValidation | NumberValidation,
        Field(discriminator="kind"),
    ]

    def parse_answer(self, question, value):
        value = clean_text(value, SHORT_TEXT_MAX_LENGTH)
        rule = question.get("validation")
        if value and rule:
            match rule["kind"]:
                case "email":
                    check_email(value)
                case "url":
                    check_url(value)
                case "number":
                    check_number(value, NumberValidation.model_validate(rule))
                case "length":
                    check_length(value, LengthValidation.model_validate(rule))
        return value or None


class LongTextConfig(StrictModel):
    """Config of a paragraph question."""

    max_length: int | None = Field(default=None, ge=1, le=LONG_TEXT_MAX_LENGTH)


class LongText(QuestionType):
    """Multi-line text with an optional maximum length."""

    key = "long_text"
    label = _("Paragraph")
    config_model = LongTextConfig
    validation_type = Annotated[LengthValidation, Field(discriminator="kind")]

    def parse_answer(self, question, value):
        value = clean_text(value, LONG_TEXT_MAX_LENGTH)
        max_length = self.config_of(question).max_length
        if max_length and len(value) > max_length:
            raise AnswerError("too_long")
        rule = question.get("validation")
        if value and rule:
            check_length(value, LengthValidation.model_validate(rule))
        return value or None


class Email(QuestionType):
    """Email address."""

    key = "email"
    label = _("Email")

    def parse_answer(self, question, value):
        value = clean_text(value, SHORT_TEXT_MAX_LENGTH)
        check_email(value)
        return value
