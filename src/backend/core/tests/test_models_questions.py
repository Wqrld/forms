"""Unit tests for the Question model."""

from django.core.exceptions import ValidationError

import pytest

from core import factories, models

pytestmark = pytest.mark.django_db


def test_models_questions_str():
    """The str representation is the title, or the type for an untitled question."""
    assert str(factories.QuestionFactory(title="Name")) == "Name"
    assert str(factories.QuestionFactory(title="")) == "short_text"


def test_models_questions_ordered_by_position():
    """Questions of a form come back in position order."""
    form = factories.FormFactory()
    second = factories.QuestionFactory(form=form, position=1)
    first = factories.QuestionFactory(form=form, position=0)

    assert list(form.questions.all()) == [first, second]


def test_models_questions_type_unknown():
    """The type must be a registered one."""
    with pytest.raises(ValidationError, match="is not a valid choice"):
        factories.QuestionFactory(type="hologram")


def test_models_questions_config_normalised():
    """The config is validated and stored with its defaults filled in."""
    question = factories.QuestionFactory(type="linear_scale", config={"max": 7})

    question.refresh_from_db()
    assert question.config == {"min": 1, "max": 7, "min_label": "", "max_label": ""}


def test_models_questions_config_invalid():
    """An invalid config is reported on the config field."""
    with pytest.raises(ValidationError) as excinfo:
        factories.QuestionFactory(type="single_choice", config={"options": []})

    assert "config" in excinfo.value.message_dict


def test_models_questions_config_unknown_key():
    """Unknown config keys are rejected."""
    with pytest.raises(ValidationError) as excinfo:
        factories.QuestionFactory(type="short_text", config={"foo": 1})

    assert "config" in excinfo.value.message_dict


def test_models_questions_validation_supported():
    """Text questions accept a validation rule."""
    question = factories.QuestionFactory(validation={"kind": "number", "min": 0})

    assert question.validation == {"kind": "number", "min": 0.0, "max": None}


def test_models_questions_validation_unsupported():
    """Types without validation rules refuse them."""
    with pytest.raises(ValidationError) as excinfo:
        factories.QuestionFactory(type="date", validation={"kind": "email"})

    assert "validation" in excinfo.value.message_dict


def test_models_questions_validation_invalid():
    """An invalid rule is rejected."""
    with pytest.raises(ValidationError) as excinfo:
        factories.QuestionFactory(validation={"kind": "regex", "pattern": "."})

    assert "validation" in excinfo.value.message_dict


def test_models_questions_save_and_delete_flag_draft_changed():
    """Editing questions bumps the draft revision and flags unpublished changes."""
    form = factories.FormFactory(has_unpublished_changes=False)

    question = factories.QuestionFactory(form=form)
    assert (form.draft_revision, form.has_unpublished_changes) == (1, True)

    question.title = "Changed"
    question.save()
    assert form.draft_revision == 2

    question.delete()
    assert form.draft_revision == 3
    assert models.Form.objects.get(pk=form.pk).draft_revision == 3


def test_models_questions_to_schema():
    """A question serialises as stored in versions."""
    question = factories.SingleChoiceQuestionFactory(title="Coming?", required=True)

    assert question.to_schema() == {
        "id": str(question.id),
        "key": "coming",
        "type": "single_choice",
        "title": "Coming?",
        "description": "",
        "required": True,
        "config": {
            "options": [{"id": "o1", "label": "Yes"}, {"id": "o2", "label": "No"}],
            "allow_other": False,
        },
        "validation": None,
    }
