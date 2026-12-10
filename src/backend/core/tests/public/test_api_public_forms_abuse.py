"""Test the abuse controls of the public API: operator switches, caps, blocked forms."""

from unittest import mock

from django.conf import settings
from django.contrib import admin
from django.test import override_settings

import pytest
from freezegun import freeze_time
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.tests.public.conftest import login, submit

pytestmark = pytest.mark.django_db


def retrieve(client, form):
    """Get the respondent view of the form."""
    return client.get(f"/api/v1.0/public/forms/{form.slug}/")


# Public responses switched off by the operator


@override_settings(FORMS_ALLOW_PUBLIC_RESPONSES=False)
def test_api_public_forms_public_disabled_anonymous_needs_login(client, form):
    """An existing public form is treated as open to signed-in users only."""
    content = retrieve(client, form).json()

    assert content["reason"] == "login_required"
    assert list(content["schema"]) == ["title"]
    response = submit(client, form)
    assert response.status_code == 401
    assert not form.responses.exists()


@override_settings(FORMS_ALLOW_PUBLIC_RESPONSES=False)
def test_api_public_forms_public_disabled_signed_in_can_respond(client, form):
    """Signed-in users can still answer."""
    login(client)

    assert retrieve(client, form).json()["can_respond"] is True
    assert submit(client, form).status_code == 201


@override_settings(FORMS_ALLOW_PUBLIC_RESPONSES=False)
def test_api_forms_update_public_reach_refused_when_disabled():
    """The public reach cannot be chosen, the other ones can."""
    form = factories.FormFactory(response_reach="restricted")
    client = _owner_client(form)

    refused = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"response_reach": "public"},
        format="json",
        HTTP_IF_MATCH=str(form.draft_revision),
    )
    accepted = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"response_reach": "authenticated"},
        format="json",
        HTTP_IF_MATCH=str(form.draft_revision),
    )

    assert refused.status_code == 400
    assert refused.json()["errors"][0]["code"] == "public_responses_disabled"
    assert accepted.status_code == 200


@override_settings(FORMS_ALLOW_PUBLIC_RESPONSES=False)
def test_api_forms_create_defaults_to_authenticated_when_public_disabled():
    """A new form does not start as a public one."""
    client = _owner_client(factories.FormFactory())

    response = client.post("/api/v1.0/forms/", {"title": "Poll"}, format="json")

    assert response.status_code == 201
    assert response.json()["response_reach"] == "authenticated"


def _owner_client(form):
    """A client of an owner of the form."""
    user = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=user, role="owner")
    client = APIClient()
    client.force_authenticate(user)
    return client


# Cap on the responses


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=2)
def test_api_public_forms_submit_max_responses(client, form):
    """Once the cap is reached the form is closed, as the respond page sees it."""
    statuses = [submit(client, form).status_code for _ in range(3)]

    assert statuses == [201, 201, 403]
    assert form.responses.count() == 2
    content = retrieve(client, form).json()
    assert content["reason"] == "closed"
    assert content["can_respond"] is False
    last = submit(client, form)
    assert last.json()["errors"][0]["code"] == "form_closed"


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=None)
def test_api_public_forms_submit_max_responses_unlimited(client, form):
    """None means no cap."""
    form.response_count = 10**6
    form.save()

    assert submit(client, form).status_code == 201


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=1)
def test_api_public_forms_submit_max_responses_checked_under_the_lock(client, form):
    """Two requests that both passed the early check cannot exceed the cap."""
    assert submit(client, form).status_code == 201

    with mock.patch("core.api.viewsets.get_respond_blocker", return_value=None):
        response = submit(client, form)

    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "form_closed"
    assert form.responses.count() == 1


# Schedule and per-form limit


@freeze_time("2026-03-10T12:00:00Z")
def test_api_public_forms_not_yet_open(client, form):
    """Before the opening date the page gets the date, and no questions."""
    form.opens_at = "2026-03-11T08:00:00Z"
    form.save()

    content = retrieve(client, form).json()

    assert content["reason"] == "not_yet_open"
    assert content["can_respond"] is False
    assert content["opens_at"] == "2026-03-11T08:00:00Z"
    assert list(content["schema"]) == ["title"]
    response = submit(client, form)
    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "form_not_open"
    assert not form.responses.exists()


def test_api_public_forms_opens_and_closes_with_the_clock(client, form):
    """The form takes responses in the window only, with the reason once it is closed."""
    form.opens_at = "2026-03-10T10:00:00Z"
    form.closes_at = "2026-03-10T14:00:00Z"
    form.settings.closed_message = "Over"
    form.save()

    with freeze_time("2026-03-10T09:59:59Z"):
        assert retrieve(client, form).json()["reason"] == "not_yet_open"
        assert submit(client, form).status_code == 403
    with freeze_time("2026-03-10T10:00:00Z"):
        assert retrieve(client, form).json()["can_respond"] is True
        assert submit(client, form).status_code == 201
    with freeze_time("2026-03-10T14:00:00Z"):
        content = retrieve(client, form).json()
        assert content["reason"] == "closed"
        assert content["closed_reason"] == "schedule"
        assert content["closed_message"] == "Over"
        assert content["schema"]["questions"]
        assert "opens_at" not in content
        response = submit(client, form)
        assert response.status_code == 403
        assert response.json()["errors"][0]["code"] == "form_closed"
    assert form.responses.count() == 1


def test_api_public_forms_closed_reason_manual(client, form):
    """A form switched off says so."""
    form.accepting_responses = False
    form.save()

    assert retrieve(client, form).json()["closed_reason"] == "manual"


def test_api_public_forms_form_max_responses(client, form):
    """The limit of the form closes it, with the reason."""
    form.max_responses = 2
    form.save()

    statuses = [submit(client, form).status_code for _ in range(3)]

    assert statuses == [201, 201, 403]
    content = retrieve(client, form).json()
    assert content["reason"] == "closed"
    assert content["closed_reason"] == "full"
    assert form.responses.count() == 2


def test_api_public_forms_form_max_responses_last_place_taken_once(client, form):
    """Two requests that passed the early check for the last place: one 201, one closed."""
    form.max_responses = 1
    form.save()

    with mock.patch("core.api.viewsets.get_respond_blocker", return_value=None):
        statuses = [submit(client, form).status_code, submit(client, form).status_code]

    assert statuses == [201, 403]
    assert form.responses.count() == 1


def test_api_public_forms_not_yet_open_checked_under_the_lock(client, form):
    """The opening date is also checked when the early check was passed."""
    form.opens_at = "2999-01-01T00:00:00Z"
    form.save()

    with mock.patch("core.api.viewsets.get_respond_blocker", return_value=None):
        response = submit(client, form)

    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "form_not_open"


def test_api_public_forms_not_yet_open_login_wins(client, form):
    """Who may not answer is told so, not about the date."""
    form.response_reach = "authenticated"
    form.opens_at = "2999-01-01T00:00:00Z"
    form.save()

    content = retrieve(client, form).json()

    assert content["reason"] == "login_required"
    assert "opens_at" not in content


# Blocked forms


def test_api_public_forms_blocked_not_found(client, form):
    """A blocked form does not exist for respondents."""
    models.Form.objects.filter(pk=form.pk).update(is_blocked=True)

    assert retrieve(client, form).status_code == 404
    assert submit(client, form).status_code == 404
    assert not form.responses.exists()


def test_api_forms_retrieve_blocked_is_visible_read_only():
    """Authors see that the form is blocked, and cannot change it."""
    form = factories.FormFactory(is_blocked=True)
    client = _owner_client(form)

    assert client.get(f"/api/v1.0/forms/{form.id}/").json()["is_blocked"] is True
    client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"is_blocked": False, "title": "Still blocked"},
        format="json",
        HTTP_IF_MATCH=str(form.draft_revision),
    )
    form.refresh_from_db()
    assert form.is_blocked is True
    assert form.title == "Still blocked"


def test_admin_forms_block_and_unblock_actions():
    """Operators block and unblock forms from the admin list."""
    form = factories.FormFactory()
    model_admin = admin.site._registry[models.Form]  # pylint: disable=protected-access
    queryset = models.Form.objects.filter(pk=form.pk)

    with mock.patch.object(model_admin, "message_user"):
        model_admin.block_forms(None, queryset)
        form.refresh_from_db()
        assert form.is_blocked is True
        model_admin.unblock_forms(None, queryset)
        form.refresh_from_db()
        assert form.is_blocked is False


# Restricted forms never leak their schema


@pytest.mark.parametrize("field", ["accepting_responses", "status"])
@pytest.mark.parametrize(
    "reach, signed_in, reason",
    [
        ("restricted", False, "login_required"),
        ("restricted", True, "not_invited"),
        ("authenticated", False, "login_required"),
    ],
)
# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def test_api_public_forms_retrieve_closed_hides_schema_from_strangers(  # noqa: PLR0913
    client, form, reach, signed_in, reason, field
):
    """Whoever could not respond if the form was open only gets its title, closed or not."""
    form.response_reach = reach
    setattr(form, field, False if field == "accepting_responses" else "closed")
    form.save()
    if signed_in:
        login(client)

    content = retrieve(client, form).json()

    assert content["reason"] == reason
    assert list(content["schema"]) == ["title"]
    assert "closed_message" not in content


def test_api_public_forms_retrieve_closed_restricted_invited_sees_schema(client, form):
    """An invited user of a closed restricted form still sees the closed state and schema."""
    form.response_reach = "restricted"
    form.accepting_responses = False
    form.save()
    factories.FormAccessFactory(form=form, user=login(client), role="reader")

    content = retrieve(client, form).json()

    assert content["reason"] == "closed"
    assert content["schema"]["questions"]


# Per-form throttle


def test_api_public_forms_submit_form_throttle_ignores_invalid_requests(client, form):
    """Invalid submissions do not use the budget of the form."""
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"response_submit_form": "1/minute"}):
        invalid = [submit(client, form, answers={}).status_code for _ in range(3)]
        first = submit(client, form).status_code
        second = submit(client, form).status_code

    assert invalid == [400, 400, 400]
    assert (first, second) == (201, 429)


def test_api_public_forms_submit_form_throttle_ignores_unknown_slugs(client, form):
    """Random slugs and closed forms do not use the budget either."""
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"response_submit_form": "1/minute"}):
        for _ in range(3):
            client.post("/api/v1.0/public/forms/nope/responses/", {}, format="json")
        form.accepting_responses = False
        form.save()
        closed = submit(client, form).status_code
        form.accepting_responses = True
        form.save()
        first = submit(client, form).status_code

    assert closed == 403
    assert first == 201


def test_api_public_forms_submit_form_throttle_after_ip_throttle(client, form):
    """Requests refused by the per-IP throttle do not count for the form."""
    url = f"/api/v1.0/public/forms/{form.slug}/responses/"
    payload = {"version": 1, "answers": {form.name_id: "Ann"}}
    rates = {"response_submit": "1/minute", "response_submit_form": "3/minute"}
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, rates):
        assert client.post(url, payload, format="json", REMOTE_ADDR="10.0.0.1").status_code == 201
        for _ in range(5):
            assert (
                client.post(url, payload, format="json", REMOTE_ADDR="10.0.0.1").status_code == 429
            )
        # Two budget units are left for other clients.
        assert client.post(url, payload, format="json", REMOTE_ADDR="10.0.0.2").status_code == 201
        assert client.post(url, payload, format="json", REMOTE_ADDR="10.0.0.3").status_code == 201
        assert client.post(url, payload, format="json", REMOTE_ADDR="10.0.0.4").status_code == 429


# Proxies


def test_api_public_forms_submit_num_proxies_ignores_spoofed_forwarded_for(client, form):
    """With one proxy only its own X-Forwarded-For entry counts: spoofing gains no bucket."""
    url = f"/api/v1.0/public/forms/{form.slug}/responses/"
    payload = {"version": 1, "answers": {form.name_id: "Ann"}}
    rest_framework = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}

    def post(forwarded):
        return client.post(
            url, payload, format="json", HTTP_X_FORWARDED_FOR=forwarded, REMOTE_ADDR="172.16.0.1"
        ).status_code

    with (
        override_settings(REST_FRAMEWORK=rest_framework),
        mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"response_submit": "2/minute"}),
    ):
        statuses = [post(f"6.6.6.{index}, 203.0.113.9") for index in range(3)]
        other_client = post("6.6.6.1, 203.0.113.10")

    assert statuses == [201, 201, 429]
    assert other_client == 201
