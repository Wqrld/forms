"""Test the creation of forms of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models

pytestmark = pytest.mark.django_db


def test_api_forms_create_anonymous():
    """Anonymous users cannot create forms."""
    response = APIClient().post("/api/v1.0/forms/", {"title": "Poll"}, format="json")

    assert response.status_code == 401
    assert not models.Form.objects.exists()


def test_api_forms_create_authenticated():
    """The creator becomes the owner of a draft form with one empty question."""
    user = factories.UserFactory()
    client = APIClient()
    client.force_login(user)

    response = client.post("/api/v1.0/forms/", {"title": "Poll"}, format="json")

    assert response.status_code == 201
    form = models.Form.objects.get()
    content = response.json()
    assert content["id"] == str(form.id)
    assert content["title"] == "Poll"
    assert content["status"] == "draft"
    assert content["user_role"] == "owner"
    assert content["is_favorite"] is False
    assert content["current_version"] is None
    assert content["draft_revision"] == form.draft_revision
    assert content["abilities"]["destroy"] is True
    assert [(q["type"], q["position"]) for q in content["questions"]] == [("short_text", 0)]
    assert form.creator == user
    assert form.accesses.get().role == "owner"
    assert form.accesses.get().user == user


def test_api_forms_create_default_values():
    """Without a payload, the form gets the default title, settings and reach."""
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.post("/api/v1.0/forms/", {}, format="json")

    assert response.status_code == 201
    content = response.json()
    assert content["title"] == "Untitled form"
    assert content["response_reach"] == "public"
    assert content["link_reach"] == "restricted"
    assert content["settings"]["collect_email"] == "none"


def test_api_forms_create_with_settings():
    """The settings can be given at creation, and are validated."""
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.post(
        "/api/v1.0/forms/",
        {"settings": {"collect_email": "verified"}, "response_reach": "authenticated"},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["settings"]["collect_email"] == "verified"
    assert response.json()["response_reach"] == "authenticated"


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "x" * 256},
        {"settings": {"collect_email": "always"}},
        {"settings": "nope"},
        {"response_reach": "everyone"},
    ],
)
def test_api_forms_create_invalid(payload):
    """Invalid payloads are rejected and create nothing."""
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.post("/api/v1.0/forms/", payload, format="json")

    assert response.status_code == 400
    assert not models.Form.objects.exists()


def test_api_forms_create_ignores_read_only_fields():
    """The server owns the id, status, slug and link configuration."""
    client = APIClient()
    client.force_login(factories.UserFactory())

    response = client.post(
        "/api/v1.0/forms/",
        {"status": "published", "slug": "mine", "link_reach": "public", "draft_revision": 9},
        format="json",
    )

    assert response.status_code == 201
    form = models.Form.objects.get()
    assert form.status == "draft"
    assert form.slug != "mine"
    assert form.link_reach == "restricted"
    assert form.draft_revision < 9
