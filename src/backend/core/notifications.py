"""Helpers of the response notifications: signed unsubscribe links and mail contexts."""

from django.conf import settings
from django.core import signing
from django.utils.formats import date_format
from django.utils.timezone import localtime

from core.questions import get_question_type

UNSUBSCRIBE_SALT = "forms.notifications.unsubscribe"

# How many question/answer pairs a notification lists, and how long an answer can be.
MAX_ANSWERS = 10
MAX_ANSWER_LENGTH = 300


def make_unsubscribe_token(subscription):
    """A signed, timestamped token that turns the subscription off."""
    return signing.TimestampSigner(salt=UNSUBSCRIBE_SALT).sign(str(subscription.pk))


def read_unsubscribe_token(token):
    """Return the id of the subscription of a valid token, or None (tampered, expired)."""
    try:
        return signing.TimestampSigner(salt=UNSUBSCRIBE_SALT).unsign(
            token, max_age=settings.NOTIFICATION_UNSUBSCRIBE_MAX_AGE
        )
    except signing.BadSignature:  # SignatureExpired is a BadSignature
        return None


def truncate(text, length=MAX_ANSWER_LENGTH):
    """Cut a text to `length` characters, ending with an ellipsis if it was longer."""
    return text if len(text) <= length else text[: length - 1].rstrip() + "…"


def build_answer_rows(response, max_rows=MAX_ANSWERS, max_length=MAX_ANSWER_LENGTH):
    """
    The `(question title, text)` pairs of the answered questions of a response, in the order of
    its version, each text rendered by the question type. Returns `(rows, hidden_count)` where
    `hidden_count` is the number of answers beyond `max_rows`, left out to keep the mail short.
    """
    rows = []
    for question in response.form_version.schema["questions"]:
        value = response.answers.get(question["id"])
        if value in (None, "", [], {}):
            continue
        try:
            text = get_question_type(question["type"]).render_text(question, value)
        except KeyError:  # a type that does not exist anymore
            continue
        if text:
            rows.append({"question": question["title"], "answer": truncate(text, max_length)})
    return rows[:max_rows], max(len(rows) - max_rows, 0)


def format_date(value):
    """A date in the active language."""
    return date_format(localtime(value), "DATETIME_FORMAT")
