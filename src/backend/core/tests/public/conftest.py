"""Fixtures of the public API tests."""

import pytest
from rest_framework.test import APIClient

from core import factories


@pytest.fixture(name="form")
def form_fixture():
    """A published public form with a required text question and an optional scale."""
    form = factories.FormFactory(response_reach="public")
    name = factories.QuestionFactory(form=form, title="Name", required=True)
    scale = factories.QuestionFactory(
        form=form, type="linear_scale", title="Mood", config={"min": 1, "max": 5}
    )
    form.publish(form.creator)
    form.name_id, form.scale_id = str(name.id), str(scale.id)
    return form


@pytest.fixture(name="client")
def client_fixture():
    """An anonymous client."""
    return APIClient()


def login(client, user=None):
    """Authenticate the client and return its user."""
    user = user or factories.UserFactory()
    client.force_authenticate(user)
    return user


def submit(client, form, answers=None, **data):
    """Submit answers to the form, by default a valid submission of the current version."""
    payload = {
        "version": form.current_version.number,
        "answers": {form.name_id: "Ann"} if answers is None else answers,
        **data,
    }
    return client.post(f"/api/v1.0/public/forms/{form.slug}/responses/", payload, format="json")
