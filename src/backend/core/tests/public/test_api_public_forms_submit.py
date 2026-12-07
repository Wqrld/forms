"""Test the submission of responses of the public API."""

from unittest import mock

import pytest
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.tests.public.conftest import login, submit

pytestmark = pytest.mark.django_db


def test_api_public_forms_submit_anonymous(client, form):
    """An answer is stored by question id, without any respondent."""
    form.settings.confirmation_message = "Thanks!"
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)

    response = submit(client, form, {form.name_id: " Ann ", form.scale_id: 4})

    assert response.status_code == 201
    assert response.json() == {"confirmation_message": "Thanks!"}
    answer = form.responses.get()
    assert answer.answers == {form.name_id: "Ann", form.scale_id: 4}
    assert answer.number == 1
    assert answer.form_version == form.current_version
    assert answer.respondent is None
    assert answer.respondent_email is None
    assert answer.client_fingerprint is None
    form.refresh_from_db()
    assert form.response_count == 1
    assert form.last_response_at is not None


def test_api_public_forms_submit_numbers_follow_each_other_after_a_deletion(client, form):
    """Response numbers are never reused."""
    submit(client, form)
    submit(client, form)
    form.responses.get(number=1).delete()

    submit(client, form)

    assert sorted(form.responses.values_list("number", flat=True)) == [2, 3]


def test_api_public_forms_submit_drops_unknown_questions(client, form):
    """Answers that match no question are not stored."""
    submit(client, form, {form.name_id: "Ann", "not-a-question": "x"})

    assert form.responses.get().answers == {form.name_id: "Ann"}


@pytest.mark.parametrize(
    "reach,actor,expected",
    [
        ("public", "anonymous", 201),
        ("public", "stranger", 201),
        ("authenticated", "anonymous", 401),
        ("authenticated", "stranger", 201),
        ("restricted", "anonymous", 401),
        ("restricted", "stranger", 403),
        ("restricted", "reader", 201),
    ],
)
def test_api_public_forms_submit_reach(client, form, reach, actor, expected):
    """Who can respond depends on the response reach of the form."""
    form.response_reach = reach
    form.save()
    if actor != "anonymous":
        user = login(client)
        if actor == "reader":
            factories.FormAccessFactory(form=form, user=user, role="reader")

    response = submit(client, form)

    assert response.status_code == expected
    assert form.responses.count() == (expected == 201)


def test_api_public_forms_submit_error_codes(client, form):
    """Refusals carry a stable code."""
    form.response_reach = "authenticated"
    form.save()
    assert submit(client, form).json()["errors"][0]["code"] == "login_required"
    login(client)
    form.response_reach = "restricted"
    form.save()
    assert submit(client, form).json()["errors"][0]["code"] == "not_invited"


@pytest.mark.parametrize("field", ["accepting_responses", "status"])
def test_api_public_forms_submit_closed(client, form, field):
    """A closed form refuses responses."""
    setattr(form, field, False if field == "accepting_responses" else "closed")
    form.save()

    response = submit(client, form)

    assert response.status_code == 403
    assert response.json()["errors"][0]["code"] == "form_closed"
    assert not form.responses.exists()


def test_api_public_forms_submit_never_published(client):
    """A form never published cannot be answered."""
    form = factories.FormFactory(response_reach="public")
    response = client.post(
        f"/api/v1.0/public/forms/{form.slug}/responses/",
        {"version": 1, "answers": {}},
        format="json",
    )

    assert response.status_code == 404


def test_api_public_forms_submit_trashed(client, form):
    """A form in the trash cannot be answered."""
    form.soft_delete()

    assert submit(client, form).status_code == 404
    assert not form.responses.exists()


def test_api_public_forms_submit_invalid_answers(client, form):
    """Every invalid answer is reported with its question id and a code."""
    response = submit(client, form, {form.name_id: "", form.scale_id: 9})

    assert response.status_code == 400
    assert {(e["attr"], e["code"]) for e in response.json()["errors"]} == {
        (f"answers.{form.name_id}", "required"),
        (f"answers.{form.scale_id}", "out_of_range"),
    }
    assert not form.responses.exists()


@pytest.mark.parametrize(
    "payload", [{}, {"version": 1}, {"answers": {}}, {"version": 0, "answers": {}}]
)
def test_api_public_forms_submit_malformed(client, form, payload):
    """The version and the answers are required."""
    response = client.post(f"/api/v1.0/public/forms/{form.slug}/responses/", payload, format="json")

    assert response.status_code == 400


def test_api_public_forms_submit_nul_character(client, form):
    """The NUL character is refused, the database cannot store it."""
    response = submit(client, form, {form.name_id: "a\x00b"})

    assert response.status_code == 400
    assert response.json()["errors"][0]["code"] == "invalid_character"


def test_api_public_forms_submit_outdated_version_still_compatible(client, form):
    """Answers given to an older version that fit the current one are accepted."""
    factories.QuestionFactory(form=form, title="Optional")
    form.mark_draft_changed()
    form.publish(form.creator)

    response = submit(client, form, version=1)

    assert response.status_code == 201
    assert form.responses.get().form_version.number == 2


def test_api_public_forms_submit_outdated_version_incompatible(client, form):
    """Answers given to an older version that do not fit the current one are refused."""
    factories.QuestionFactory(form=form, title="New", required=True)
    form.mark_draft_changed()
    form.publish(form.creator)

    response = submit(client, form, version=1)

    assert response.status_code == 409
    assert response.json()["errors"][0]["code"] == "version_outdated"
    assert not form.responses.exists()


def test_api_public_forms_submit_unpublished_changes_ignored(client, form):
    """Answers are validated against the published version, not the draft."""
    factories.QuestionFactory(form=form, title="Draft only", required=True)
    form.mark_draft_changed()

    assert submit(client, form).status_code == 201


def test_api_public_forms_submit_honeypot(client, form):
    """Bots filling the honeypot get a success, but nothing is stored."""
    response = submit(client, form, hp_trap="https://spam.example.org")

    assert response.status_code == 201
    assert not models.Response.objects.exists()
    form.refresh_from_db()
    assert form.response_count == 0


def test_api_public_forms_submit_empty_honeypot(client, form):
    """An empty honeypot is what humans send."""
    assert submit(client, form, hp_trap="").status_code == 201


def test_api_public_forms_submit_signed_in_respondent(client, form):
    """The signed-in respondent is recorded, without their email by default."""
    user = login(client)

    submit(client, form)

    answer = form.responses.get()
    assert answer.respondent == user
    assert answer.respondent_email is None


def test_api_public_forms_submit_verified_email(client, form):
    """The email of the signed-in respondent is stored as verified."""
    form.settings.collect_email = "verified"
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    user = login(client)

    submit(client, form, respondent_email="other@example.org")

    answer = form.responses.get()
    assert answer.respondent_email == user.email
    assert answer.email_verified is True


def test_api_public_forms_submit_typed_email(client, form):
    """A typed email is required, and stored as not verified."""
    form.settings.collect_email = "input"
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)

    missing = submit(client, form)
    invalid = submit(client, form, respondent_email="nope")
    valid = submit(client, form, respondent_email="ann@example.org")

    assert missing.status_code == 400
    assert invalid.status_code == 400
    assert valid.status_code == 201
    answer = form.responses.get()
    assert answer.respondent_email == "ann@example.org"
    assert answer.email_verified is False


def test_api_public_forms_submit_limit_one_response(client, form):
    """A signed-in respondent can answer once if the form is limited."""
    form.settings.limit_one_response = True
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    login(client)

    first = submit(client, form)
    second = submit(client, form)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["errors"][0]["code"] == "already_responded"


def test_api_public_forms_submit_throttled_per_ip(client, form):
    """A client IP can only submit so many times."""
    url = f"/api/v1.0/public/forms/{form.slug}/responses/"
    payload = {"version": 1, "answers": {form.name_id: "Ann"}}

    def post(ip):
        return client.post(url, payload, format="json", REMOTE_ADDR=ip).status_code

    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"response_submit": "2/minute"}):
        statuses = [post("10.0.0.1") for _ in range(3)]
        other_ip_status = post("10.0.0.2")

    assert statuses == [201, 201, 429]
    assert other_ip_status == 201


def test_api_public_forms_submit_throttled_per_form(client, form):
    """A form can only receive so many submissions, from anywhere."""
    other = factories.FormFactory(response_reach="public")
    factories.QuestionFactory(form=other)
    other.publish(other.creator)
    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"response_submit_form": "2/minute"}):
        statuses = [submit(client, form).status_code for _ in range(3)]
        other_status = client.post(
            f"/api/v1.0/public/forms/{other.slug}/responses/",
            {"version": 1, "answers": {}},
            format="json",
        ).status_code

    assert statuses == [201, 201, 429]
    assert other_status == 201
