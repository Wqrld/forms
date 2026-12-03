"""Test the update of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


def _headers(form):
    return {"HTTP_IF_MATCH": str(form.draft_revision)}


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_update_matrix_partial(actor):
    """Editors, administrators and owners (and edit links granting it) can update a form."""
    form = factories.FormFactory(title="Before")
    client = get_client(actor, form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/", {"title": "After"}, format="json", **_headers(form)
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    form.refresh_from_db()
    assert form.title == ("After" if actor in CAN_UPDATE else "Before")


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_update_matrix_full(actor):
    """A full update follows the same rules."""
    form = factories.FormFactory(title="Before")
    client = get_client(actor, form)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/",
        {"title": "After", "description": "", "settings": {}, "response_reach": "public"},
        format="json",
        **_headers(form),
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)


def test_api_forms_update_bumps_draft_revision():
    """Changing the draft bumps the revision, flags unpublished changes and returns both."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")], has_unpublished_changes=False)
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"title": "New title", "description": "Hello"},
        format="json",
        **_headers(form),
    )

    assert response.status_code == 200
    content = response.json()
    form.refresh_from_db()
    assert content["title"] == form.title == "New title"
    assert content["description"] == form.description == "Hello"
    assert content["draft_revision"] == form.draft_revision == 1
    assert form.has_unpublished_changes is True


def test_api_forms_update_response_reach_is_not_draft_content():
    """The respondent reach is not part of the published versions: no revision bump."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")], has_unpublished_changes=False)
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"response_reach": "authenticated"},
        format="json",
        **_headers(form),
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert form.response_reach == "authenticated"
    assert form.draft_revision == 0
    assert form.has_unpublished_changes is False


def test_api_forms_update_settings_are_merged():
    """A partial settings object only changes the given settings."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    form.settings = models.FormSettings(privacy_notice="Notice")
    form.save()
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"settings": {"collect_email": "verified"}},
        format="json",
        **_headers(form),
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert form.settings.collect_email == "verified"
    assert form.settings.privacy_notice == "Notice"


def test_api_forms_update_settings_invalid():
    """Invalid settings are reported by name."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"settings": {"collect_email": "always"}},
        format="json",
        **_headers(form),
    )

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == "settings.collect_email"


def test_api_forms_update_read_only_fields():
    """Status, slug, link configuration and revision cannot be set by an update."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    slug = form.slug
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"status": "published", "slug": "mine", "link_reach": "public", "draft_revision": 9},
        format="json",
        **_headers(form),
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert (form.status, form.slug, form.link_reach, form.draft_revision) == (
        "draft",
        slug,
        "restricted",
        0,
    )


def test_api_forms_update_if_match_conflict():
    """An outdated If-Match is refused and changes nothing."""
    user = factories.UserFactory()
    form = factories.FormFactory(title="Before", users=[(user, "editor")])
    factories.QuestionFactory(form=form)  # bumps the revision
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/", {"title": "After"}, format="json", HTTP_IF_MATCH="0"
    )

    assert response.status_code == 412
    assert response.json()["errors"][0]["code"] == "draft_conflict"
    form.refresh_from_db()
    assert form.title == "Before"


def test_api_forms_update_if_match_quoted():
    """The revision can be sent as a quoted entity tag."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/", {"title": "After"}, format="json", HTTP_IF_MATCH='"0"'
    )

    assert response.status_code == 200


def test_api_forms_update_if_match_required():
    """An update without If-Match is refused."""
    user = factories.UserFactory()
    form = factories.FormFactory(title="Before", users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(f"/api/v1.0/forms/{form.id}/", {"title": "After"}, format="json")

    assert response.status_code == 428
    assert response.json()["errors"][0]["code"] == "precondition_required"
    form.refresh_from_db()
    assert form.title == "Before"


def test_api_forms_update_does_not_overwrite_concurrent_revision():
    """An update only writes the fields it changes."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    client.patch(f"/api/v1.0/forms/{form.id}/", {"title": "One"}, format="json", HTTP_IF_MATCH="0")
    response = client.patch(
        f"/api/v1.0/forms/{form.id}/", {"title": "Two"}, format="json", HTTP_IF_MATCH="1"
    )

    assert response.status_code == 200
    assert response.json()["draft_revision"] == 2


def test_api_forms_update_trashed():
    """A trashed form cannot be updated."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/", {"title": "After"}, format="json", **_headers(form)
    )

    assert response.status_code == 403
