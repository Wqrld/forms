"""Fixtures of the responses tests."""

import pytest

from core import factories


@pytest.fixture(name="form")
def form_fixture():
    """A published form with a text question and a scale question, and two responses."""
    form = factories.FormFactory(title="Poll")
    name = factories.QuestionFactory(form=form, title="Name")
    scale = factories.QuestionFactory(
        form=form, type="linear_scale", title="Mood", config={"min": 1, "max": 5}
    )
    form.publish(form.creator)
    form.name_id, form.scale_id = str(name.id), str(scale.id)
    factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        number=1,
        respondent_email="ann@example.org",
        answers={form.name_id: "Ann", form.scale_id: 4},
    )
    factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        number=2,
        answers={form.name_id: "Bob", form.scale_id: 2},
    )
    form.response_count = 2
    form.save(update_fields=["response_count"])
    return form
