"""Role x ability matrix for Form.get_abilities."""

from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

import pytest

from core import factories, models

pytestmark = pytest.mark.django_db

ABILITIES = [
    "accesses_manage",
    "accesses_view",
    "destroy",
    "drive_link_manage",
    "duplicate",
    "favorite",
    "hard_delete",
    "invite_owner",
    "link_configuration",
    "notifications_subscribe",
    "partial_update",
    "publish",
    "responses_delete",
    "responses_export",
    "responses_list",
    "restore",
    "retrieve",
    "toggle_accepting",
    "update",
    "version_restore",
    "versions_list",
]

READER = {
    "accesses_view",
    "duplicate",
    "favorite",
    "notifications_subscribe",
    "responses_export",
    "responses_list",
    "retrieve",
    "versions_list",
}
EDITOR = READER | {
    "drive_link_manage",
    "partial_update",
    "publish",
    "toggle_accepting",
    "update",
    "version_restore",
}
ADMIN = EDITOR | {
    "accesses_manage",
    "destroy",
    "link_configuration",
    "responses_delete",
}
OWNER = ADMIN | {"hard_delete", "invite_owner", "restore"}

GRANTED = {"reader": READER, "editor": EDITOR, "administrator": ADMIN, "owner": OWNER}


def granted(abilities):
    """Names of the abilities that are granted."""
    return {name for name, value in abilities.items() if value is True}


def test_models_forms_abilities_declared():
    """The matrix covers exactly the abilities returned by the model."""
    abilities = factories.FormFactory().get_abilities(AnonymousUser())

    assert set(abilities) == set(ABILITIES) | {"link_select_options"}


@pytest.mark.parametrize("role", GRANTED)
def test_models_forms_abilities_explicit_role(role):
    """Each role gets its abilities from an explicit access."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, role)])

    abilities = form.get_abilities(user)

    assert granted(abilities) == GRANTED[role]
    assert abilities["link_select_options"] == {
        "restricted": None,
        "authenticated": ["reader", "editor"],
        "public": ["reader", "editor"],
    }


@pytest.mark.parametrize("role", GRANTED)
def test_models_forms_abilities_team_role(role):
    """Roles can also come from a team."""
    user = factories.UserFactory()
    user.teams = ["team-a"]
    form = factories.FormFactory()
    factories.FormAccessFactory(form=form, user=None, team="team-a", role=role)

    assert granted(form.get_abilities(user)) == GRANTED[role]


def test_models_forms_abilities_stranger_restricted():
    """A user without access and a restricted link gets nothing."""
    form = factories.FormFactory()

    abilities = form.get_abilities(factories.UserFactory())

    assert granted(abilities) == set()
    assert abilities["link_select_options"] == {}


def test_models_forms_abilities_anonymous_restricted():
    """Anonymous users get nothing on a restricted form."""
    assert granted(factories.FormFactory().get_abilities(AnonymousUser())) == set()


LINK_EXCLUDED = {"accesses_view", "responses_list", "responses_export"}


@pytest.mark.parametrize(
    "link_reach,link_role,authenticated,expected",
    [
        (
            "public",
            "reader",
            False,
            {"retrieve", "versions_list"},
        ),
        (
            "public",
            "editor",
            False,
            {
                "retrieve",
                "versions_list",
                "update",
                "partial_update",
                "publish",
                "toggle_accepting",
                "version_restore",
                "drive_link_manage",
            },
        ),
        ("authenticated", "editor", False, set()),
        ("authenticated", "reader", True, READER - LINK_EXCLUDED),
        ("authenticated", "editor", True, EDITOR - LINK_EXCLUDED),
    ],
)
def test_models_forms_abilities_link_role_stranger(link_reach, link_role, authenticated, expected):
    """The edit link grants its role to strangers, but never access management or responses."""
    form = factories.FormFactory(link_reach=link_reach, link_role=link_role)
    user = factories.UserFactory() if authenticated else AnonymousUser()

    assert granted(form.get_abilities(user)) == expected


def test_models_forms_abilities_link_role_raises_lower_role():
    """The link role raises a lower explicit role, and never lowers a higher one."""
    form = factories.FormFactory(link_reach="authenticated", link_role="editor")
    reader, admin = factories.UserFactory(), factories.UserFactory()
    factories.FormAccessFactory(form=form, user=reader, role="reader")
    factories.FormAccessFactory(form=form, user=admin, role="administrator")

    assert granted(form.get_abilities(reader)) == EDITOR
    assert granted(form.get_abilities(admin)) == ADMIN


@pytest.mark.parametrize("role", GRANTED)
def test_models_forms_abilities_deleted(role):
    """A trashed form can only be retrieved, restored or hard deleted, by its owner."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, role)], deleted_at=timezone.now())

    expected = {"retrieve", "restore", "hard_delete"} if role == "owner" else set()
    assert granted(form.get_abilities(user)) == expected


def test_models_forms_abilities_annotated_roles():
    """Abilities use the `user_roles` annotation when present (no extra query)."""
    user = factories.UserFactory()
    factories.FormFactory(users=[(user, "editor")])
    form = models.Form.objects.annotate_user_roles(user).get()

    with CaptureQueriesContext(connection) as queries:
        assert granted(form.get_abilities(user)) == EDITOR
    assert len(queries) == 0
