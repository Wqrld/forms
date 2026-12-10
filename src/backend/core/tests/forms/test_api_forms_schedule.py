"""Test the schedule and the response limit of a form in the forms API."""

from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

import pytest
from freezegun import freeze_time
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db

NOW = "2026-03-10T12:00:00Z"
URL = "/api/v1.0/forms/{}/"


def patch(client, form, data, **kwargs):
    """Patch the form, with the draft revision it has."""
    return client.patch(
        URL.format(form.id), data, format="json", HTTP_IF_MATCH=str(form.draft_revision), **kwargs
    )


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_schedule_matrix(actor):
    """Whoever can update a form can set its schedule and limit."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = patch(client, form, {"closes_at": "2030-01-01T10:00:00Z", "max_responses": 5})

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    form.refresh_from_db()
    assert (form.max_responses == 5) is (actor in CAN_UPDATE)


def test_api_forms_schedule_is_live_not_draft():
    """The schedule applies at once: no revision bump, no unpublished changes, no If-Match."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "editor")], has_unpublished_changes=False, status="published"
    )
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        URL.format(form.id),
        {"opens_at": "2030-01-01T10:00:00Z", "max_responses": 3},
        format="json",
    )

    assert response.status_code == 200
    content = response.json()
    assert content["opens_at"] == "2030-01-01T10:00:00Z"
    assert content["closes_at"] is None
    assert content["max_responses"] == 3
    assert content["response_state"] == "not_yet_open"
    form.refresh_from_db()
    assert form.draft_revision == 0
    assert form.has_unpublished_changes is False


def test_api_forms_schedule_mixed_with_draft_needs_if_match():
    """A write that also touches the draft still needs the revision."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(URL.format(form.id), {"title": "x", "max_responses": 3}, format="json")

    assert response.status_code == 428


def test_api_forms_schedule_can_be_cleared():
    """Null removes the opening, the closing and the limit."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "owner")],
        opens_at=timezone.now(),
        closes_at=timezone.now() + timedelta(days=1),
        max_responses=4,
    )
    client = APIClient()
    client.force_authenticate(user)

    response = patch(client, form, {"opens_at": None, "closes_at": None, "max_responses": None})

    assert response.status_code == 200
    form.refresh_from_db()
    assert (form.opens_at, form.closes_at, form.max_responses) == (None, None, None)


def test_api_forms_schedule_closes_before_opens():
    """The closing date must be after the opening date."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")], opens_at="2030-01-02T00:00:00Z")
    client = APIClient()
    client.force_authenticate(user)

    for closes_at in ("2030-01-01T00:00:00Z", "2030-01-02T00:00:00Z"):
        response = patch(client, form, {"closes_at": closes_at})
        assert response.status_code == 400
        assert "closes_at" in response.json()["errors"][0]["attr"]
    # Also when moving the opening past the existing closing date.
    form.closes_at = "2030-01-03T00:00:00Z"
    form.save()
    assert patch(client, form, {"opens_at": "2030-01-04T00:00:00Z"}).status_code == 400


@pytest.mark.parametrize("value", [0, -1, 1.5, "many"])
def test_api_forms_schedule_max_responses_invalid(value):
    """The limit is a positive integer."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    assert patch(client, form, {"max_responses": value}).status_code == 400


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=10)
def test_api_forms_schedule_max_responses_within_operator_cap():
    """The limit of a form cannot exceed the operator's cap."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    assert patch(client, form, {"max_responses": 11}).status_code == 400
    assert patch(client, form, {"max_responses": 10}).status_code == 200


def test_api_forms_schedule_naive_datetime_is_not_accepted_as_garbage():
    """Something that is not a date is refused."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    assert patch(client, form, {"opens_at": "tomorrow"}).status_code == 400


def test_api_forms_schedule_in_list_and_detail():
    """The list and the detail expose the state and the schedule."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "owner")],
        opens_at="2030-01-01T10:00:00Z",
        max_responses=2,
        status="published",
    )
    client = APIClient()
    client.force_authenticate(user)

    listed = client.get("/api/v1.0/forms/").json()["results"][0]
    detail = client.get(URL.format(form.id)).json()

    for content in (listed, detail):
        assert content["response_state"] == "not_yet_open"
        assert content["opens_at"] == "2030-01-01T10:00:00Z"
        assert content["closes_at"] is None
        assert content["max_responses"] == 2


def test_api_forms_schedule_not_copied_on_duplicate():
    """A copy starts without schedule nor limit."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "owner")], opens_at="2030-01-01T10:00:00Z", max_responses=2
    )
    client = APIClient()
    client.force_authenticate(user)

    content = client.post(f"/api/v1.0/forms/{form.id}/duplicate/").json()

    assert content["opens_at"] is None
    assert content["max_responses"] is None


# State computation


def published(**kwargs):
    """A published form."""
    form = factories.FormFactory(**kwargs)
    form.publish(None)
    return form


@freeze_time(NOW)
def test_models_forms_response_state_boundaries():
    """The form opens at `opens_at` included and closes at `closes_at` included."""
    now = timezone.now()
    form = published(opens_at=now + timedelta(seconds=1), closes_at=now + timedelta(hours=1))
    assert form.response_state == "not_yet_open"
    assert form.is_open is False

    with freeze_time(now + timedelta(seconds=1)):
        assert form.response_state == "open"
        assert form.is_open is True
    with freeze_time(now + timedelta(hours=1) - timedelta(microseconds=1)):
        assert form.response_state == "open"
    with freeze_time(now + timedelta(hours=1)):
        assert form.response_state == "closed_schedule"
        assert form.is_open is False


@freeze_time(NOW)
def test_models_forms_response_state_full():
    """The form is full when it received its limit."""
    form = published(max_responses=2, response_count=1)
    assert form.response_state == "open"
    form.response_count = 2
    assert form.response_state == "closed_full"


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=3)
def test_models_forms_response_limit_is_the_lowest():
    """The operator's cap applies when it is lower than the form's, and the other way."""
    form = published(max_responses=5, response_count=3)
    assert form.response_limit == 3
    assert form.response_state == "closed_full"
    form.max_responses = 2
    assert form.response_limit == 2


@override_settings(FORMS_MAX_RESPONSES_PER_FORM=None)
def test_models_forms_response_limit_without_operator_cap():
    """Without any cap there is no limit."""
    assert published(response_count=10**6).response_limit is None
    assert published(max_responses=7).response_limit == 7


@freeze_time(NOW)
def test_models_forms_response_state_precedence():
    """Never published, then the manual switch, then the schedule, then the limit."""
    now = timezone.now()
    assert factories.FormFactory(status="draft").response_state == "draft"
    form = published(
        accepting_responses=False,
        opens_at=now + timedelta(days=1),
        max_responses=1,
        response_count=1,
    )
    assert form.response_state == "closed_manual"
    form.accepting_responses = True
    assert form.response_state == "not_yet_open"
    form.opens_at = None
    form.closes_at = now - timedelta(days=1)
    assert form.response_state == "closed_schedule"
    form.closes_at = None
    assert form.response_state == "closed_full"
    form.deleted_at = now
    assert form.response_state == "closed_manual"


def test_models_forms_max_responses_minimum():
    """The model refuses a limit of zero."""
    form = factories.FormFactory.build(max_responses=0)
    with pytest.raises(models.ValidationError):
        form.full_clean(exclude=["creator"])
