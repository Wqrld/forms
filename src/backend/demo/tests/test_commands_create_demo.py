"""Test the `create_demo` management command"""

from datetime import timedelta
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.utils import timezone

import pytest

from core import models
from core.questions import QUESTION_TYPES, clean_answers

from demo import defaults

pytestmark = pytest.mark.django_db


SMALL_NB_OBJECTS = {
    "users": 10,
    "form_owners": 2,
    "responses_per_form": 10,
    "accesses_per_form": 2,
    "invitations_per_form": 1,
    "history_days": 30,
}


@mock.patch("demo.defaults.NB_OBJECTS", SMALL_NB_OBJECTS)
@override_settings(DEBUG=True)
def test_commands_create_demo():
    """The create_demo management command should create objects as expected."""
    call_command("create_demo")

    assert models.User.objects.count() == 11

    dev_user = models.User.objects.get(email="forms@example.org")
    assert dev_user.sub == "forms@example.org"
    assert dev_user.language == "en-us"


@mock.patch("demo.defaults.NB_OBJECTS", SMALL_NB_OBJECTS)
@override_settings(DEBUG=True)
def test_commands_create_demo_forms():
    """The demo forms should be published, answered, shared and consistent."""
    call_command("create_demo")

    assert models.Form.objects.count() == 2 * len(defaults.FORMS)
    forms = models.Form.objects.all()
    assert {form.status for form in forms} == {"draft", "published", "closed"}
    assert forms.filter(deleted_at__isnull=False).count() == 2
    assert {form.response_reach for form in forms} == {"public", "authenticated", "restricted"}
    assert models.Form.objects.get(slug="d0-offsite").creator.email == "forms@example.org"

    # Every question type of the registry is covered.
    used = set(models.Question.objects.values_list("type", flat=True))
    assert used == set(QUESTION_TYPES)

    for form in forms:
        if form.status == "draft":
            assert form.current_version is None
            assert form.has_unpublished_changes is True
            assert form.responses.count() == 0
            continue
        assert form.current_version.number == 1
        assert form.has_unpublished_changes is False
        assert form.current_version.schema["questions"]
        assert form.response_count == form.responses.count() > 0
        assert form.last_response_at == max(form.responses.values_list("submitted_at", flat=True))
        numbers = sorted(form.responses.values_list("number", flat=True))
        assert numbers == list(range(1, form.response_count + 1))

    closed = models.Form.objects.get(slug="d0-meetup")
    assert closed.accepting_responses is False

    # Responses are valid against the schema of their version and spread over the last 30 days.
    oldest = timezone.now() - timedelta(days=31)
    for response in models.Response.objects.select_related("form_version"):
        questions = response.form_version.schema["questions"]
        assert clean_answers(questions, response.answers) == response.answers
        assert oldest < response.submitted_at <= timezone.now()

    # Accesses with varied roles and pending invitations for the share modal.
    for form in forms:
        assert form.accesses.filter(role="owner", user=form.creator).exists()
        assert form.accesses.count() == 3
        assert form.invitations.count() == 1
    assert {access.role for access in models.FormAccess.objects.all()} >= {
        "owner",
        "administrator",
        "editor",
        "reader",
    }
    assert all(
        invitation.email.endswith("@example.org") for invitation in models.Invitation.objects.all()
    )


@mock.patch("demo.defaults.NB_OBJECTS", SMALL_NB_OBJECTS)
@override_settings(DEBUG=True)
def test_commands_create_demo_is_deterministic():
    """Two runs should generate the same answers."""
    call_command("create_demo")
    first = list(
        models.Response.objects.order_by("form__slug", "number").values_list("answers", flat=True)
    )
    models.Form.objects.all().delete()
    models.User.objects.all().delete()

    call_command("create_demo")
    second = list(
        models.Response.objects.order_by("form__slug", "number").values_list("answers", flat=True)
    )
    assert first == second


@override_settings(DEBUG=False)
def test_commands_create_demo_not_in_debug():
    """The create_demo management command should refuse to run when DEBUG is False."""
    with pytest.raises(CommandError):
        call_command("create_demo")

    assert models.User.objects.exists() is False
