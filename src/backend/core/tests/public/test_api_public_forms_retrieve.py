"""Test the respondent view of a form of the public API."""

import pytest

from core import factories
from core.tests.public.conftest import login

pytestmark = pytest.mark.django_db


def retrieve(client, form):
    """Get the respondent view of the form."""
    return client.get(f"/api/v1.0/public/forms/{form.slug}/")


def test_api_public_forms_retrieve_published_schema(client, form):
    """The published schema is served to anonymous respondents, without caching."""
    response = retrieve(client, form)

    assert response.status_code == 200
    assert response["Cache-Control"] == "private, max-age=0"
    assert response.json() == {
        "version": 1,
        "schema": form.current_version.schema,
        "can_respond": True,
        "reason": None,
    }


def test_api_public_forms_retrieve_never_the_draft(client, form):
    """Changes of the draft are invisible until they are published."""
    form.title = "Secret draft title"
    form.save()
    factories.QuestionFactory(form=form, title="Draft question")
    form.mark_draft_changed()

    content = retrieve(client, form).json()

    assert content["schema"]["title"] != "Secret draft title"
    assert len(content["schema"]["questions"]) == 2


def test_api_public_forms_retrieve_never_published(client):
    """A form that was never published does not exist for respondents."""
    form = factories.FormFactory(response_reach="public")

    assert retrieve(client, form).status_code == 404


def test_api_public_forms_retrieve_trashed(client, form):
    """A form in the trash does not exist for respondents."""
    form.soft_delete()

    assert retrieve(client, form).status_code == 404


def test_api_public_forms_retrieve_unknown_slug(client):
    """An unknown slug does not exist."""
    assert client.get("/api/v1.0/public/forms/unknown/").status_code == 404


def test_api_public_forms_retrieve_not_by_id(client, form):
    """Forms are identified by slug, never by id."""
    assert client.get(f"/api/v1.0/public/forms/{form.id}/").status_code == 404


def test_api_public_forms_retrieve_closed(client, form):
    """A form that does not accept responses tells so, with its closed message."""
    form.accepting_responses = False
    form.settings.closed_message = "Come back later"
    form.save()

    content = retrieve(client, form).json()

    assert content["can_respond"] is False
    assert content["reason"] == "closed"
    assert content["closed_message"] == "Come back later"
    assert content["schema"]["questions"]


def test_api_public_forms_retrieve_authenticated_reach_anonymous(client, form):
    """A form for signed-in users only exposes its title to anonymous visitors."""
    form.response_reach = "authenticated"
    form.save()

    content = retrieve(client, form).json()

    assert content["reason"] == "login_required"
    assert content["can_respond"] is False
    assert content["schema"] == {"title": form.current_version.schema["title"]}


def test_api_public_forms_retrieve_authenticated_reach(client, form):
    """Signed-in users can respond, and get their email."""
    form.response_reach = "authenticated"
    form.save()
    user = login(client)

    content = retrieve(client, form).json()

    assert content["can_respond"] is True
    assert content["user_email"] == user.email


def test_api_public_forms_retrieve_restricted_not_invited(client, form):
    """Signed-in users without an access to a restricted form are not invited."""
    form.response_reach = "restricted"
    form.save()
    login(client)

    content = retrieve(client, form).json()

    assert content["reason"] == "not_invited"
    assert list(content["schema"]) == ["title"]


def test_api_public_forms_retrieve_restricted(client, form):
    """Users with an access to a restricted form can respond."""
    form.response_reach = "restricted"
    form.save()
    user = login(client)
    factories.FormAccessFactory(form=form, user=user, role="reader")

    assert retrieve(client, form).json()["can_respond"] is True


def test_api_public_forms_retrieve_verified_email_needs_login(client, form):
    """A form that collects verified emails needs a signed-in respondent."""
    form.settings.collect_email = "verified"
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)

    assert retrieve(client, form).json()["reason"] == "login_required"


def test_api_public_forms_retrieve_already_responded(client, form):
    """A respondent of a form limited to one response is told they already answered."""
    form.settings.limit_one_response = True
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    user = login(client)
    factories.ResponseFactory(form=form, form_version=form.current_version, respondent=user)

    assert retrieve(client, form).json()["reason"] == "already_responded"
