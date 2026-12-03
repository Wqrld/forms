"""Unit tests for the Response model."""

from django.core.exceptions import ValidationError
from django.db.models import RestrictedError

import pytest

from core import factories

pytestmark = pytest.mark.django_db


def test_models_responses_str():
    """The str representation shows the number and the form."""
    response = factories.ResponseFactory(number=4, form__title="Lunch")

    assert str(response) == "Response #4 to Lunch"


def test_models_responses_defaults():
    """A response has empty answers, no identity and a submission date."""
    response = factories.ResponseFactory()

    assert response.answers == {}
    assert response.respondent is None
    assert response.respondent_email is None
    assert response.email_verified is False
    assert response.submitted_at is not None


def test_models_responses_answers_roundtrip():
    """Answers keyed by question id are stored as JSON."""
    answers = {"q1": "hello", "q2": {"options": ["o1"]}, "q3": 4}
    response = factories.ResponseFactory(answers=answers)

    response.refresh_from_db()
    assert response.answers == answers


def test_models_responses_number_unique_per_form():
    """Response numbers are unique within a form."""
    response = factories.ResponseFactory(number=1)

    factories.ResponseFactory(number=1)  # another form
    with pytest.raises(ValidationError):
        factories.ResponseFactory(form=response.form, form_version=response.form_version, number=1)


def test_models_responses_version_must_belong_to_form():
    """A response cannot reference the version of another form."""
    other_version = factories.FormVersionFactory()

    with pytest.raises(ValidationError, match="belongs to another form"):
        factories.ResponseFactory(form_version=other_version)


def test_models_responses_version_restricted():
    """A version that has responses cannot be deleted on its own."""
    response = factories.ResponseFactory()

    with pytest.raises(RestrictedError):
        response.form_version.delete()


def test_models_responses_kept_when_respondent_deleted():
    """Deleting a respondent account keeps their response, anonymised."""
    respondent = factories.UserFactory()
    response = factories.ResponseFactory(respondent=respondent)

    respondent.delete()

    response.refresh_from_db()
    assert response.respondent is None


def test_models_responses_ordered_latest_first():
    """Responses are listed from the most recent."""
    first = factories.ResponseFactory()
    second = factories.ResponseFactory(
        form=first.form, form_version=first.form_version, number=first.number + 1
    )

    assert list(first.form.responses.all()) == [second, first]
