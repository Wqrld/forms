"""Base class of the question type registry and shared helpers."""

from typing import Any

from django.utils.translation import gettext_lazy as _

from pydantic import BaseModel, ConfigDict, TypeAdapter

# Hard cap on the number of free-text values returned by an aggregator.
AGGREGATE_SAMPLE_SIZE = 50


class AnswerError(Exception):
    """An answer is invalid. `code` is a stable, machine readable error code."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


class AnswersValidationError(Exception):
    """Some answers of a submission are invalid. `errors` maps question ids to error codes."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__(errors)


class StrictModel(BaseModel):
    """Base of the config and validation models: unknown keys are rejected."""

    model_config = ConfigDict(extra="forbid")


class EmptyConfig(StrictModel):
    """Config of the types that have no option."""


class QuestionType:
    """
    A question type: one instance per type, registered in `registry.QUESTION_TYPES`.

    Methods receive the question as serialised in a `FormVersion.schema`
    (`{"id", "type", "title", "required", "config", "validation", ...}`).
    """

    key: str
    label: str
    answerable = True
    config_model: type[BaseModel] = EmptyConfig
    # Pydantic type (e.g. a discriminated union) of `Question.validation`, if supported.
    validation_type: Any = None

    # Authoring

    def clean_config(self, raw):
        """Validate a raw config and return it normalised. Raise ValueError if invalid."""
        return self.config_model.model_validate(raw or {}).model_dump(mode="json")

    def clean_validation(self, raw):
        """Validate a raw validation rule and return it normalised (or None)."""
        if not raw:
            return None
        if self.validation_type is None:
            raise ValueError(_("This question type does not support validation rules."))
        return TypeAdapter(self.validation_type).validate_python(raw).model_dump(mode="json")

    def config_of(self, question):
        """Return the parsed config of a serialised question."""
        return self.config_model.model_validate(question.get("config") or {})

    # Answers

    @staticmethod
    def is_empty(value):
        """Whether a raw value counts as "not answered"."""
        return value is None or value in ("", [], {})

    def clean_answer(self, question, value):
        """
        Validate a raw answer and return its normalised form, or None if not answered.
        Raise AnswerError if the answer is invalid.
        """
        if self.is_empty(value):
            if question.get("required"):
                raise AnswerError("required")
            return None
        answer = self.parse_answer(question, value)
        if answer is None and question.get("required"):
            raise AnswerError("required")
        return answer

    def parse_answer(self, question, value):
        """Validate and normalise a non-empty raw answer (None if it is blank in effect)."""
        raise NotImplementedError

    # Output

    def render_text(self, question, value):  # pylint: disable=unused-argument
        """Human readable text of a stored answer (emails, individual view)."""
        return str(value)

    def export_value(self, question, value):
        """Value of a stored answer in an export cell (str, int or float)."""
        return self.render_text(question, value)

    def aggregate(self, question, values):  # pylint: disable=unused-argument
        """Summary of the non-empty stored answers of a question (default: a sample)."""
        return {"count": len(values), "answers": values[:AGGREGATE_SAMPLE_SIZE]}


def clean_text(value, max_length):
    """Return a stripped string, raising AnswerError if it is not a string or too long."""
    if not isinstance(value, str):
        raise AnswerError("invalid_type")
    value = value.strip()
    if len(value) > max_length:
        raise AnswerError("too_long")
    return value


def option_label(config, option_id):
    """Label of an option id, falling back to the id if the option no longer exists."""
    return next((o.label for o in config.options if o.id == option_id), option_id)
