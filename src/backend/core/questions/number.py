"""The number question type."""

import math
from decimal import Decimal

from django.utils.translation import gettext_lazy as _

from pydantic import Field, model_validator

from .base import AnswerError, QuestionType, StrictModel

# Beyond this, a float loses integer precision (and spreadsheets too).
MAX_ABS_VALUE = 10**15
# Number of bins of the summary histogram, when there are more distinct values than this.
HISTOGRAM_BINS = 10


class NumberConfig(StrictModel):
    """Config of a number question: optional bounds, step and number of decimals."""

    min: float | None = Field(default=None, ge=-MAX_ABS_VALUE, le=MAX_ABS_VALUE)
    max: float | None = Field(default=None, ge=-MAX_ABS_VALUE, le=MAX_ABS_VALUE)
    step: float | None = Field(default=None, gt=0, le=MAX_ABS_VALUE)
    # Maximum number of decimals: 0 for whole numbers only, None for no limit.
    decimals: int | None = Field(default=None, ge=0, le=10)

    @model_validator(mode="after")
    def check_bounds(self):
        """Ensure min <= max."""
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("min must be lower than or equal to max")
        return self


def to_number(decimal):
    """An int if the decimal is a whole number, a float otherwise."""
    return int(decimal) if decimal == decimal.to_integral_value() else float(decimal)


class Number(QuestionType):
    """A number, stored as a JSON number."""

    key = "number"
    label = _("Number")
    config_model = NumberConfig

    def parse_answer(self, question, value):
        config = self.config_of(question)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AnswerError("invalid_type")
        if not math.isfinite(value) or abs(value) > MAX_ABS_VALUE:
            raise AnswerError("invalid_number")
        number = Decimal(str(value)).normalize()
        if (config.min is not None and number < Decimal(str(config.min))) or (
            config.max is not None and number > Decimal(str(config.max))
        ):
            raise AnswerError("out_of_range")
        if config.decimals is not None and -number.as_tuple().exponent > config.decimals:
            raise AnswerError("too_many_decimals")
        if config.step is not None:
            origin = Decimal(str(config.min)) if config.min is not None else Decimal(0)
            if (number - origin) % Decimal(str(config.step)) != 0:
                raise AnswerError("invalid_step")
        return to_number(number)

    def export_value(self, question, value):
        return value

    def aggregate(self, question, values):
        numbers = [Decimal(str(value)) for value in values]
        if not numbers:
            return {"count": 0, "sum": None, "average": None, "min": None, "max": None, "bins": []}
        total = sum(numbers)
        low, high = min(numbers), max(numbers)
        return {
            "count": len(numbers),
            "sum": to_number(total),
            "average": round(float(total / len(numbers)), 2),
            "min": to_number(low),
            "max": to_number(high),
            "bins": self.bins(numbers, low, high),
        }

    @staticmethod
    def bins(numbers, low, high):
        """Histogram: a bin per distinct value if there are few, else equal-width ranges."""
        distinct = sorted(set(numbers))
        if len(distinct) <= HISTOGRAM_BINS:
            return [
                {"from": to_number(n), "to": to_number(n), "count": numbers.count(n)}
                for n in distinct
            ]
        width = (high - low) / HISTOGRAM_BINS
        counts = [0] * HISTOGRAM_BINS
        for number in numbers:
            counts[min(int((number - low) / width), HISTOGRAM_BINS - 1)] += 1
        return [
            {
                "from": round(float(low + width * index), 6),
                "to": round(float(low + width * (index + 1)), 6),
                "count": count,
            }
            for index, count in enumerate(counts)
        ]
