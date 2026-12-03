"""Unit tests for FormAccess, Invitation, LinkTrace and FormFavorite."""

from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError
from django.utils import timezone

import pytest

from core import factories, models

pytestmark = pytest.mark.django_db

ROLES = ["reader", "editor", "administrator", "owner"]


# FormAccess


def test_models_form_accesses_str():
    """The str representation shows the user, role and form."""
    access = factories.FormAccessFactory(role="editor", form__title="Lunch")

    assert str(access) == f"{access.user} is editor in form Lunch"


def test_models_form_accesses_unique_user():
    """A user has at most one access per form."""
    access = factories.FormAccessFactory()

    with pytest.raises(ValidationError, match="This user is already in this form."):
        factories.FormAccessFactory(form=access.form, user=access.user)


def test_models_form_accesses_unique_team():
    """A team has at most one access per form."""
    access = factories.FormAccessFactory(user=None, team="team-a")

    with pytest.raises(ValidationError, match="This team is already in this form."):
        factories.FormAccessFactory(form=access.form, user=None, team="team-a")


def test_models_form_accesses_user_xor_team():
    """An access targets a user or a team, not both and not none."""
    with pytest.raises(ValidationError):
        factories.FormAccessFactory(user=factories.UserFactory(), team="team-a")
    with pytest.raises(ValidationError):
        factories.FormAccessFactory(user=None, team="")


def test_models_form_accesses_target_key():
    """The target key tells users and teams apart."""
    user_access = factories.FormAccessFactory()
    team_access = factories.FormAccessFactory(user=None, team="team-a")

    assert user_access.target_key == f"user:{user_access.user_id}"
    assert team_access.target_key == "team:team-a"


def test_models_form_accesses_get_role():
    """The role of a user on the form comes from user and team accesses."""
    user = factories.UserFactory()
    user.teams = ["team-a"]
    access = factories.FormAccessFactory(role="reader")
    factories.FormAccessFactory(form=access.form, user=user, role="editor")
    factories.FormAccessFactory(form=access.form, user=None, team="team-a", role="administrator")

    assert access.get_role(user) == "administrator"
    assert access.get_role(AnonymousUser()) is None


@pytest.mark.parametrize("user_role", [None, "reader", "editor"])
@pytest.mark.parametrize("target_role", ROLES)
def test_models_form_accesses_abilities_unprivileged(user_role, target_role):
    """Readers, editors and strangers cannot manage accesses."""
    user = factories.UserFactory()
    access = factories.FormAccessFactory(role=target_role)
    if user_role:
        factories.FormAccessFactory(form=access.form, user=user, role=user_role)

    abilities = access.get_abilities(user)

    assert abilities["destroy"] is False
    assert abilities["update"] is False
    assert abilities["partial_update"] is False
    assert abilities["set_role_to"] == []
    assert abilities["retrieve"] is False


def test_models_form_accesses_abilities_own_access_retrievable():
    """Users can always retrieve their own access."""
    access = factories.FormAccessFactory(role="reader")

    assert access.get_abilities(access.user)["retrieve"] is True
    assert access.get_abilities(AnonymousUser())["retrieve"] is False


def test_models_form_accesses_abilities_team_access_not_retrievable_by_anonymous():
    """A team access has no user: anonymous users must not match it."""
    access = factories.FormAccessFactory(user=None, team="team-a")

    assert access.get_abilities(AnonymousUser())["retrieve"] is False


@pytest.mark.parametrize("target_role", ["reader", "editor", "administrator"])
def test_models_form_accesses_abilities_administrator(target_role):
    """Administrators manage non-owner accesses but cannot grant ownership."""
    user = factories.UserFactory()
    access = factories.FormAccessFactory(role=target_role)
    factories.FormAccessFactory(form=access.form, user=user, role="administrator")

    abilities = access.get_abilities(user)

    assert abilities["destroy"] is True
    assert abilities["update"] is True
    assert abilities["retrieve"] is True
    assert abilities["set_role_to"] == ["reader", "editor", "administrator"]


def test_models_form_accesses_abilities_administrator_on_owner():
    """Administrators cannot touch an owner."""
    user = factories.UserFactory()
    access = factories.FormAccessFactory(role="owner")
    factories.FormAccessFactory(form=access.form, user=user, role="administrator")

    abilities = access.get_abilities(user)

    assert abilities["destroy"] is False
    assert abilities["update"] is False
    assert abilities["set_role_to"] == []
    assert abilities["retrieve"] is True


@pytest.mark.parametrize("target_role", ["reader", "editor", "administrator"])
def test_models_form_accesses_abilities_owner(target_role):
    """Owners manage every non-owner access and can promote to owner."""
    user = factories.UserFactory()
    access = factories.FormAccessFactory(role=target_role)
    factories.FormAccessFactory(form=access.form, user=user, role="owner")

    abilities = access.get_abilities(user)

    assert abilities["destroy"] is True
    assert abilities["set_role_to"] == ["reader", "editor", "administrator", "owner"]


def test_models_form_accesses_abilities_last_owner_is_protected():
    """The only owner cannot be removed nor demoted."""
    access = factories.FormAccessFactory(role="owner")

    abilities = access.get_abilities(access.user)

    assert abilities["destroy"] is False
    assert abilities["update"] is False
    assert abilities["set_role_to"] == []


def test_models_form_accesses_abilities_one_of_several_owners():
    """With several owners, an owner can be removed or demoted by an owner."""
    access = factories.FormAccessFactory(role="owner")
    factories.FormAccessFactory(form=access.form, role="owner")

    abilities = access.get_abilities(access.user)

    assert abilities["destroy"] is True
    assert abilities["update"] is True
    assert abilities["set_role_to"] == ["reader", "editor", "administrator", "owner"]


def test_models_form_accesses_abilities_use_annotated_roles():
    """The user_roles annotation avoids the roles query."""
    user = factories.UserFactory()
    access = factories.FormAccessFactory(role="reader")
    factories.FormAccessFactory(form=access.form, user=user, role="administrator")

    annotated = models.FormAccess.objects.annotate_user_roles(user).get(pk=access.pk)

    assert annotated.get_abilities(user)["destroy"] is True


# Invitation


def test_models_invitations_str():
    """The str representation shows the email and the form."""
    invitation = factories.InvitationFactory(email="a@example.org", form__title="Lunch")

    assert str(invitation) == "a@example.org invited to Lunch"


def test_models_invitations_unique_email_per_form():
    """An email can be invited once per form."""
    invitation = factories.InvitationFactory()

    with pytest.raises(ValidationError):
        factories.InvitationFactory(form=invitation.form, email=invitation.email)


def test_models_invitations_email_already_registered():
    """An email that belongs to a user cannot be invited."""
    user = factories.UserFactory()

    with pytest.raises(ValidationError, match="already associated to a registered user"):
        factories.InvitationFactory(email=user.email.upper())


def test_models_invitations_is_expired(settings):
    """An invitation expires after the configured duration."""
    settings.INVITATION_VALIDITY_DURATION = 3600
    invitation = factories.InvitationFactory()

    assert invitation.is_expired is False

    models.Invitation.objects.filter(pk=invitation.pk).update(
        created_at=timezone.now() - timedelta(hours=2)
    )
    invitation.refresh_from_db()
    assert invitation.is_expired is True


@pytest.mark.parametrize("user_role", [None, "reader", "editor", "administrator", "owner"])
def test_models_invitations_abilities(user_role):
    """Only administrators and owners manage invitations."""
    user = factories.UserFactory()
    invitation = factories.InvitationFactory()
    if user_role:
        factories.FormAccessFactory(form=invitation.form, user=user, role=user_role)

    expected = user_role in ("administrator", "owner")
    assert invitation.get_abilities(user) == {
        "destroy": expected,
        "update": expected,
        "partial_update": expected,
        "retrieve": expected,
    }


def test_models_invitations_abilities_anonymous():
    """Anonymous users manage nothing."""
    invitation = factories.InvitationFactory()

    assert not any(invitation.get_abilities(AnonymousUser()).values())


def test_models_invitations_annotated_roles():
    """The invitations queryset annotates user roles."""
    user = factories.UserFactory()
    invitation = factories.InvitationFactory()
    factories.FormAccessFactory(form=invitation.form, user=user, role="owner")

    annotated = models.Invitation.objects.annotate_user_roles(user).get()

    assert annotated.user_roles == ["owner"]
    assert annotated.get_abilities(user)["destroy"] is True


# User signup converts invitations


def test_models_users_new_user_converts_invitations():
    """A new user gets the accesses they were invited to, and invitations are consumed."""
    invitation = factories.InvitationFactory(role="editor")
    expired = factories.InvitationFactory(email=invitation.email, role="reader")
    models.Invitation.objects.filter(pk=expired.pk).update(
        created_at=timezone.now() - timedelta(days=30)
    )

    user = factories.UserFactory(email=invitation.email.upper())

    access = models.FormAccess.objects.get(user=user)
    assert (access.form, access.role) == (invitation.form, "editor")
    assert not models.Invitation.objects.filter(pk=invitation.pk).exists()
    assert models.Invitation.objects.filter(pk=expired.pk).exists()


def test_models_users_teams_default_empty():
    """Without a team provider, users have no team."""
    assert factories.UserFactory().teams == []


# LinkTrace & FormFavorite


def test_models_link_traces():
    """A user has one link trace per form."""
    trace = factories.LinkTraceFactory()

    assert str(trace) == f"{trace.user} trace on form {trace.form}"
    with pytest.raises(ValidationError, match="link trace already exists"):
        factories.LinkTraceFactory(form=trace.form, user=trace.user)


def test_models_form_favorites():
    """A user can favorite a form once."""
    favorite = factories.FormFavoriteFactory()

    assert str(favorite) == f"{favorite.user} favorite on form {favorite.form}"
    with pytest.raises(ValidationError, match="already targeted by a favorite"):
        factories.FormFavoriteFactory(form=favorite.form, user=favorite.user)
