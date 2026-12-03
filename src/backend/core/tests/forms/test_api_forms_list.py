"""Test the list of forms of the forms API."""

from datetime import timedelta

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from core import factories, models

pytestmark = pytest.mark.django_db


def test_api_forms_list_anonymous():
    """Anonymous users cannot list forms."""
    factories.FormFactory(link_reach="public")

    response = APIClient().get("/api/v1.0/forms/")

    assert response.status_code == 401


def test_api_forms_list_authenticated_only_accessible_forms():
    """Users list the forms they have an access to, directly or through a team."""
    user = factories.UserFactory()
    user.teams = ["team-a"]
    owned = factories.FormFactory(users=[(user, "owner")])
    shared = factories.FormFactory(users=[(user, "reader")])
    team = factories.FormFactory()
    factories.FormAccessFactory(form=team, user=None, team="team-a", role="editor")
    factories.FormFactory(link_reach="public")  # a public edit link is not an access
    factories.FormFactory()
    trashed = factories.FormFactory(users=[(user, "owner")])
    trashed.soft_delete()
    purged = factories.FormFactory(users=[(user, "owner")], hard_deleted_at=timezone.now())
    assert purged

    client = APIClient()
    client.force_authenticate(user)
    response = client.get("/api/v1.0/forms/")

    assert response.status_code == 200
    content = response.json()
    assert content["count"] == 3
    assert {item["id"] for item in content["results"]} == {
        str(owned.id),
        str(shared.id),
        str(team.id),
    }
    assert trashed.id not in {item["id"] for item in content["results"]}


def test_api_forms_list_item_content():
    """Listed forms carry their status, role, favorite flag and abilities, not their content."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    factories.QuestionFactory(form=form)
    factories.FormFavoriteFactory(form=form, user=user)

    client = APIClient()
    client.force_authenticate(user)
    item = client.get("/api/v1.0/forms/").json()["results"][0]

    assert item["id"] == str(form.id)
    assert item["title"] == form.title
    assert item["status"] == "draft"
    assert item["user_role"] == "editor"
    assert item["is_favorite"] is True
    assert item["abilities"]["update"] is True
    assert item["abilities"]["destroy"] is False
    assert "questions" not in item
    assert "settings" not in item


def test_api_forms_list_default_ordering_is_last_updated_first():
    """Forms are listed from the most recently updated one."""
    user = factories.UserFactory()
    old = factories.FormFactory(users=[(user, "owner")])
    new = factories.FormFactory(users=[(user, "owner")])
    old.save()  # updated last

    client = APIClient()
    client.force_authenticate(user)
    ids = [item["id"] for item in client.get("/api/v1.0/forms/").json()["results"]]

    assert ids == [str(old.id), str(new.id)]


def test_api_forms_list_ordering_param():
    """The `ordering` parameter sorts the forms."""
    user = factories.UserFactory()
    b = factories.FormFactory(title="B", users=[(user, "owner")])
    a = factories.FormFactory(title="A", users=[(user, "owner")])

    client = APIClient()
    client.force_authenticate(user)
    ids = [item["id"] for item in client.get("/api/v1.0/forms/?ordering=title").json()["results"]]

    assert ids == [str(a.id), str(b.id)]


def test_api_forms_list_filter_scope_mine_and_shared():
    """`mine` lists the forms the user owns, `shared` the other ones."""
    user = factories.UserFactory()
    mine = factories.FormFactory(users=[(user, "owner")])
    shared = factories.FormFactory(users=[(user, "administrator")])

    client = APIClient()
    client.force_authenticate(user)

    def ids(scope):
        results = client.get(f"/api/v1.0/forms/?scope={scope}").json()["results"]
        return [item["id"] for item in results]

    assert ids("mine") == [str(mine.id)]
    assert ids("shared") == [str(shared.id)]


def test_api_forms_list_filter_scope_favorites():
    """`favorites` lists the forms the user marked as favorite, and only theirs."""
    user = factories.UserFactory()
    favorite = factories.FormFactory(users=[(user, "reader")])
    factories.FormFactory(users=[(user, "reader")])
    factories.FormFavoriteFactory(form=favorite, user=user)
    factories.FormFavoriteFactory(form=factories.FormFactory(users=[(user, "reader")]))

    client = APIClient()
    client.force_authenticate(user)
    results = client.get("/api/v1.0/forms/?scope=favorites").json()["results"]

    assert [item["id"] for item in results] == [str(favorite.id)]


def test_api_forms_list_filter_scope_recent():
    """`recent` lists the forms updated in the last days."""
    user = factories.UserFactory()
    recent = factories.FormFactory(users=[(user, "owner")])
    old = factories.FormFactory(users=[(user, "owner")])
    models.Form.objects.filter(pk=old.pk).update(updated_at=timezone.now() - timedelta(days=60))

    client = APIClient()
    client.force_authenticate(user)
    results = client.get("/api/v1.0/forms/?scope=recent").json()["results"]

    assert [item["id"] for item in results] == [str(recent.id)]


def test_api_forms_list_filter_scope_invalid():
    """An unknown scope is a bad request."""
    client = APIClient()
    client.force_authenticate(factories.UserFactory())

    assert client.get("/api/v1.0/forms/?scope=everything").status_code == 400


def test_api_forms_list_filter_title():
    """The title filter is case and accent insensitive."""
    user = factories.UserFactory()
    match = factories.FormFactory(title="Enquête de satisfaction", users=[(user, "owner")])
    factories.FormFactory(title="Registration", users=[(user, "owner")])

    client = APIClient()
    client.force_authenticate(user)
    results = client.get("/api/v1.0/forms/?title=ENQUETE").json()["results"]

    assert [item["id"] for item in results] == [str(match.id)]


def test_api_forms_list_pagination():
    """The page size is chosen by the client, up to the maximum."""
    user = factories.UserFactory()
    for _ in range(5):
        factories.FormFactory(users=[(user, "owner")])

    client = APIClient()
    client.force_authenticate(user)
    content = client.get("/api/v1.0/forms/?page_size=2").json()

    assert content["count"] == 5
    assert len(content["results"]) == 2
    assert content["next"] is not None
