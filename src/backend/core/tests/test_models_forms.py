"""Unit tests for the Form model."""

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.db.models import RestrictedError
from django.utils import timezone

import pytest
from lasuite.drf.models.choices import LinkReachChoices

from core import factories, models

pytestmark = pytest.mark.django_db


def test_models_forms_defaults():
    """A new form is an untitled public draft with default settings."""
    form = models.Form.objects.create(creator=factories.UserFactory())

    assert form.title == "Untitled form"
    assert form.status == models.FormStatusChoices.DRAFT
    assert form.accepting_responses is True
    assert form.response_reach == LinkReachChoices.PUBLIC
    assert (form.link_reach, form.link_role) == ("restricted", "reader")
    assert form.settings == models.FormSettings()
    assert form.has_unpublished_changes is True
    assert (form.draft_revision, form.response_count) == (0, 0)
    assert form.current_version is None


def test_models_forms_str():
    """The str representation is the title."""
    assert str(factories.FormFactory(title="Team lunch")) == "Team lunch"


def test_models_forms_slug_random_and_unique():
    """Slugs are random, short, URL-safe and unique."""
    slugs = {factories.FormFactory().slug for _ in range(5)}

    assert len(slugs) == 5
    assert all(
        len(slug) <= 16 and slug.replace("-", "").replace("_", "").isalnum() for slug in slugs
    )
    with pytest.raises(ValidationError, match="Form with this Slug already exists."):
        factories.FormFactory(slug=slugs.pop())


def test_models_forms_settings_roundtrip():
    """Settings are stored as JSON and loaded back as a pydantic model."""
    form = factories.FormFactory(settings=models.FormSettings(collect_email="verified"))

    assert models.Form.objects.get(pk=form.pk).settings.collect_email == "verified"


def test_models_forms_settings_reject_unknown_choice():
    """Settings values are validated."""
    with pytest.raises(ValueError):
        models.FormSettings(collect_email="whatever")


def test_models_forms_settings_respondent_subset():
    """Only what respondents need is published."""
    subset = models.FormSettings(privacy_notice="Hello", closed_message="Bye").respondent_subset()

    assert subset["privacy_notice"] == "Hello"
    assert "closed_message" not in subset


def test_models_forms_delete_cascades():
    """Deleting a form removes its questions, versions and responses."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form)
    response = factories.ResponseFactory(form=form)
    form.current_version = response.form_version
    form.save()

    form.delete()

    assert not models.Question.objects.exists()
    assert not models.FormVersion.objects.exists()
    assert not models.Response.objects.exists()


def test_models_forms_creator_restricted():
    """A user who created forms cannot be deleted."""
    form = factories.FormFactory()

    with pytest.raises(RestrictedError):
        form.creator.delete()


# Draft tracking


def test_models_forms_mark_draft_changed():
    """Marking the draft changed bumps the revision and refreshes the instance."""
    form = factories.FormFactory(has_unpublished_changes=False)

    form.mark_draft_changed()

    assert (form.draft_revision, form.has_unpublished_changes) == (1, True)
    stored = models.Form.objects.get(pk=form.pk)
    assert (stored.draft_revision, stored.has_unpublished_changes) == (1, True)


# Publish


def test_models_forms_publish_creates_snapshot():
    """Publishing freezes the draft in version 1 and makes it current."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        title="Lunch",
        description="Where?",
        settings=models.FormSettings(privacy_notice="Hi", closed_message="x"),
    )
    second = factories.QuestionFactory(form=form, position=1, title="B", required=True)
    first = factories.SingleChoiceQuestionFactory(form=form, position=0, title="A")

    version = form.publish(user)

    form.refresh_from_db()
    assert (version.number, version.schema_version, version.published_by) == (1, "v1", user)
    assert version.published_at is not None
    assert form.current_version == version
    assert form.status == models.FormStatusChoices.PUBLISHED
    assert form.has_unpublished_changes is False
    assert version.schema["title"] == "Lunch"
    assert version.schema["description"] == "Where?"
    assert version.schema["settings"]["privacy_notice"] == "Hi"
    assert "closed_message" not in version.schema["settings"]
    assert [q["id"] for q in version.schema["questions"]] == [str(first.id), str(second.id)]
    assert version.schema["questions"][0]["config"]["options"][0] == {"id": "o1", "label": "Yes"}
    assert version.schema["questions"][1]["required"] is True


def test_models_forms_publish_snapshot_is_independent_from_draft():
    """Editing the draft after publishing does not alter the version."""
    form = factories.FormFactory(title="Before")
    question = factories.QuestionFactory(form=form, title="Q")
    version = form.publish(form.creator)

    form.title = "After"
    form.save()
    question.title = "Q2"
    question.save()

    version.refresh_from_db()
    assert version.schema["title"] == "Before"
    assert version.schema["questions"][0]["title"] == "Q"


def test_models_forms_publish_increments_numbers():
    """Each publication gets the next number."""
    form = factories.FormFactory()
    form.publish(form.creator)
    factories.QuestionFactory(form=form)

    version = form.publish(form.creator)

    assert version.number == 2
    assert list(form.versions.values_list("number", flat=True)) == [2, 1]


def test_models_forms_publish_nothing_to_publish():
    """Publishing twice without a change is refused."""
    form = factories.FormFactory()
    form.publish(form.creator)

    with pytest.raises(ValidationError) as excinfo:
        form.publish(form.creator)

    assert excinfo.value.code == "form_nothing_to_publish"
    assert form.versions.count() == 1


def test_models_forms_publish_reopens_closed_form():
    """Publishing a closed form publishes it again."""
    form = factories.FormFactory(status=models.FormStatusChoices.CLOSED)

    form.publish(form.creator)

    form.refresh_from_db()
    assert form.status == models.FormStatusChoices.PUBLISHED


# Discard / restore


def test_models_forms_discard_changes_restores_published_state():
    """Discarding brings back title, settings and questions of the current version."""
    form = factories.FormFactory(
        title="Published", settings=models.FormSettings(privacy_notice="a")
    )
    kept = factories.QuestionFactory(form=form, position=0, title="Kept")
    removed = factories.QuestionFactory(form=form, position=1, title="Removed")
    form.publish(form.creator)

    form.refresh_from_db()
    form.title = "Draft"
    form.settings = models.FormSettings(privacy_notice="b")
    form.save()
    kept.title = "Edited"
    kept.save()
    removed_id = removed.id
    removed.delete()
    factories.QuestionFactory(form=form, title="New")

    form.discard_changes()

    form.refresh_from_db()
    assert form.title == "Published"
    assert form.settings.privacy_notice == "a"
    assert form.has_unpublished_changes is False
    assert [(q.id, q.title) for q in form.questions.all()] == [
        (kept.id, "Kept"),
        (removed_id, "Removed"),
    ]


def test_models_forms_discard_changes_bumps_revision():
    """Discarding is an editor change: the revision moves."""
    form = factories.FormFactory()
    form.publish(form.creator)
    form.refresh_from_db()
    revision = form.draft_revision

    form.discard_changes()

    form.refresh_from_db()
    assert form.draft_revision == revision + 1


def test_models_forms_discard_changes_never_published():
    """There is nothing to go back to before the first publication."""
    form = factories.FormFactory()

    with pytest.raises(ValidationError) as excinfo:
        form.discard_changes()

    assert excinfo.value.code == "form_never_published"


def test_models_forms_restore_version_copies_into_draft():
    """Restoring an older version fills the draft without publishing it."""
    form = factories.FormFactory(title="One")
    question = factories.QuestionFactory(form=form, title="Old title")
    old = form.publish(form.creator)
    form.title = "Two"
    form.save()
    question.title = "New title"
    question.save()
    form.publish(form.creator)

    form.refresh_from_db()
    form.restore_version(old)

    form.refresh_from_db()
    assert form.title == "One"
    assert form.questions.get().title == "Old title"
    assert form.questions.get().id == question.id
    assert form.has_unpublished_changes is True
    assert form.current_version.number == 2


# Respondent side


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": models.FormStatusChoices.DRAFT},
        {"status": models.FormStatusChoices.CLOSED},
        {"accepting_responses": False},
        {"deleted_at": "now"},
    ],
)
def test_models_forms_can_respond_not_open(overrides):
    """Only published, open, non deleted forms accept responses."""
    if overrides.get("deleted_at"):
        overrides = {"deleted_at": timezone.now()}
    form = factories.FormFactory(status=models.FormStatusChoices.PUBLISHED)
    for key, value in overrides.items():
        setattr(form, key, value)

    assert form.can_respond(AnonymousUser()) is False


def test_models_forms_can_respond_public():
    """Anyone can answer a public published form."""
    form = factories.FormFactory(status="published", response_reach="public")

    assert form.can_respond(AnonymousUser()) is True


def test_models_forms_can_respond_authenticated():
    """Authenticated forms need a logged-in respondent."""
    form = factories.FormFactory(status="published", response_reach="authenticated")

    assert form.can_respond(AnonymousUser()) is False
    assert form.can_respond(factories.UserFactory()) is True


def test_models_forms_can_respond_restricted():
    """Restricted forms are open to collaborators only."""
    form = factories.FormFactory(status="published", response_reach="restricted")
    reader = factories.UserFactory()
    factories.FormAccessFactory(form=form, user=reader, role="reader")

    assert form.can_respond(AnonymousUser()) is False
    assert form.can_respond(factories.UserFactory()) is False
    assert form.can_respond(reader) is True


def test_models_forms_can_respond_restricted_team():
    """A team access also grants the right to respond to restricted forms."""
    form = factories.FormFactory(status="published", response_reach="restricted")
    factories.FormAccessFactory(form=form, user=None, team="team-a", role="reader")
    user = factories.UserFactory()
    user.teams = ["team-a"]

    assert form.can_respond(user) is True


# Querysets


def test_models_forms_annotate_user_roles():
    """The queryset annotates the roles of a user, explicit or through a team."""
    user = factories.UserFactory()
    user.teams = ["team-a"]
    form = factories.FormFactory(users=[(user, "editor")])
    factories.FormAccessFactory(form=form, user=None, team="team-a", role="administrator")
    factories.FormFactory(users=[(factories.UserFactory(), "owner")])

    forms = models.Form.objects.annotate_user_roles(user).order_by("created_at")

    assert [sorted(f.user_roles) for f in forms] == [["administrator", "editor"], []]
    assert forms[0].get_role(user) == "administrator"


def test_models_forms_annotate_user_roles_anonymous():
    """Anonymous users have no role."""
    factories.FormFactory()

    form = models.Form.objects.annotate_user_roles(AnonymousUser()).get()

    assert form.user_roles == []
