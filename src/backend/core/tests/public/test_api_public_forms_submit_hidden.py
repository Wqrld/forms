"""Test the hidden fields of a submission."""

import pytest

from core import models
from core.tests.public.conftest import submit

pytestmark = pytest.mark.django_db


@pytest.fixture(name="hidden_form")
def hidden_form_fixture(form):
    """The published form, declaring the hidden fields `source` and `campaign`."""
    form.settings.hidden_fields = ["source", "campaign"]
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    return form


def test_api_public_forms_submit_hidden_kept_and_filtered(client, hidden_form):
    """Declared keys are stored as text; the others are silently dropped, blank ones ignored."""
    response = submit(
        client, hidden_form, hidden={"source": "newsletter", "campaign": 12, "other": "x", "": "y"}
    )

    assert response.status_code == 201
    assert models.Response.objects.get().hidden_values == {"source": "newsletter", "campaign": "12"}


def test_api_public_forms_submit_hidden_blank_ignored(client, hidden_form):
    """A blank value stores nothing."""
    submit(client, hidden_form, hidden={"source": ""})

    assert models.Response.objects.get().hidden_values == {}


def test_api_public_forms_submit_hidden_none_declared(client, form):
    """Without declared fields, everything is dropped."""
    response = submit(client, form, hidden={"source": "newsletter"})

    assert response.status_code == 201
    assert models.Response.objects.get().hidden_values == {}


def test_api_public_forms_submit_hidden_uses_published_version(client, hidden_form):
    """Only the published version counts: an undeclared change of the draft is not applied."""
    hidden_form.settings.hidden_fields = ["draft_only"]
    hidden_form.save()

    submit(client, hidden_form, hidden={"source": "a", "draft_only": "b"})

    assert models.Response.objects.get().hidden_values == {"source": "a"}


def test_api_public_forms_submit_hidden_limit(client, hidden_form):
    """500 characters are fine, 501 are rejected."""
    ok = submit(client, hidden_form, hidden={"source": "x" * 500})
    too_long = submit(client, hidden_form, hidden={"source": "x" * 501, "campaign": "ok"})

    assert ok.status_code == 201
    assert too_long.status_code == 400
    error = too_long.json()["errors"][0]
    assert (error["code"], error["attr"]) == ("hidden_value_too_long", "hidden.source")
    assert models.Response.objects.count() == 1


def test_api_public_forms_submit_hidden_unknown_key_not_limited(client, hidden_form):
    """A dropped key is not validated."""
    response = submit(client, hidden_form, hidden={"other": "x" * 1000})

    assert response.status_code == 201


@pytest.mark.parametrize("hidden", [["a"], {"source": ["a"]}, {"source": "a\x00b"}])
def test_api_public_forms_submit_hidden_malformed(client, hidden_form, hidden):
    """Non-object payloads, non-text values and NUL characters are rejected."""
    response = submit(client, hidden_form, hidden=hidden)

    assert response.status_code == 400
