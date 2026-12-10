"""Fixtures of the Drive spreadsheet tests."""

import pytest

from core import factories


@pytest.fixture(autouse=True)
def drive_settings(settings):
    """Drive enabled in fake mode, files kept in memory."""
    settings.DRIVE_INTEGRATION_ENABLED = True
    settings.DRIVE_AUTH_MODE = "fake"
    settings.EMAIL_HOST = "smtp.example.org"
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    }
    return settings


@pytest.fixture(name="form")
def form_fixture():
    """A published form with a text question and one response."""
    form = factories.FormFactory(title="Poll")
    name = factories.QuestionFactory(form=form, title="Name")
    form.publish(form.creator)
    form.name_id = str(name.id)
    factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        number=1,
        respondent_email="ann@example.org",
        answers={form.name_id: "Ann"},
    )
    form.response_count = 1
    form.save(update_fields=["response_count"])
    return form


def actor_user(client):
    """The user an actor client is authenticated as (None for anonymous actors)."""
    return getattr(client.handler, "_force_user", None)
