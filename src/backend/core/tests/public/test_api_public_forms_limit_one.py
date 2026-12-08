"""Test the "one response per respondent" rule of the public API."""

from unittest import mock

import pytest

from core import models
from core.tests.public.conftest import login, submit

pytestmark = pytest.mark.django_db

COOKIE = "forms_rid"


@pytest.fixture(name="limited_form")
def limited_form_fixture(form):
    """The published form, accepting a single response per respondent."""
    form.settings.limit_one_response = True
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    return form


def retrieve(client, form):
    """Get the respondent view of the form."""
    return client.get(f"/api/v1.0/public/forms/{form.slug}/")


def test_api_public_forms_limit_one_signed_in_rechecked_under_the_lock(client, limited_form):
    """Two simultaneous requests that passed the early check create a single response."""
    user = login(client)
    assert submit(client, limited_form).status_code == 201

    with mock.patch("core.api.viewsets.get_respond_blocker", return_value=None):
        response = submit(client, limited_form)

    assert response.status_code == 409
    assert response.json()["errors"][0]["code"] == "already_responded"
    assert limited_form.responses.filter(respondent=user).count() == 1


def test_api_public_forms_limit_one_anonymous_cookie_set_on_retrieve(client, limited_form):
    """The anonymous respondent gets a random HttpOnly cookie, scoped to the public API."""
    response = retrieve(client, limited_form)

    cookie = response.cookies[COOKIE]
    assert len(cookie.value) >= 24
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["path"] == "/api/v1.0/public/"
    assert cookie["max-age"] == 60 * 60 * 24 * 365


def test_api_public_forms_limit_one_cookie_only_when_needed(client, form):
    """Forms without the limit, and signed-in users, are not given a cookie."""
    assert COOKIE not in retrieve(client, form).cookies


def test_api_public_forms_limit_one_cookie_not_for_signed_in(client, limited_form):
    """Signed-in respondents are identified by their account."""
    login(client)

    assert COOKIE not in retrieve(client, limited_form).cookies


def test_api_public_forms_limit_one_anonymous_second_submission_refused(client, limited_form):
    """With the same cookie, a second anonymous submission is refused."""
    retrieve(client, limited_form)

    first = submit(client, limited_form)
    second = submit(client, limited_form)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["errors"][0]["code"] == "already_responded"
    assert limited_form.responses.count() == 1
    assert retrieve(client, limited_form).json()["reason"] == "already_responded"


def test_api_public_forms_limit_one_fingerprint_is_a_hash_not_the_cookie(client, limited_form):
    """Only a hash of the cookie id is stored, and it is not shared between forms."""
    cookie = retrieve(client, limited_form).cookies[COOKIE].value
    submit(client, limited_form)

    stored = models.Response.objects.get().client_fingerprint
    assert len(stored) == 64
    assert cookie not in stored
    assert stored != cookie


def test_api_public_forms_limit_one_anonymous_rechecked_under_the_lock(client, limited_form):
    """The lock also covers anonymous respondents."""
    retrieve(client, limited_form)
    submit(client, limited_form)

    with mock.patch("core.api.viewsets.get_respond_blocker", return_value=None):
        response = submit(client, limited_form)

    assert response.status_code == 409
    assert limited_form.responses.count() == 1


def test_api_public_forms_limit_one_anonymous_without_cookie_is_best_effort(client, limited_form):
    """A respondent who drops the cookie can answer again: this is documented as best effort."""
    assert submit(client, limited_form).status_code == 201
    assert submit(client, limited_form).status_code == 201


def test_api_public_forms_limit_one_other_cookie_can_answer(client, limited_form):
    """Another respondent (another cookie) is not blocked."""
    retrieve(client, limited_form)
    submit(client, limited_form)
    client.cookies.clear()
    retrieve(client, limited_form)

    assert submit(client, limited_form).status_code == 201


def test_api_public_forms_limit_one_garbage_cookie_ignored(client, limited_form):
    """An oversized cookie is not used."""
    client.cookies[COOKIE] = "x" * 500

    assert submit(client, limited_form).status_code == 201
    assert models.Response.objects.get().client_fingerprint is None
