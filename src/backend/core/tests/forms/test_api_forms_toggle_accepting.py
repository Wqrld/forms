"""Test opening and closing a form to responses in the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_toggle_accepting_matrix(actor):
    """Editors, administrators and owners can close a form to responses."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(
        f"/api/v1.0/forms/{form.id}/toggle-accepting/",
        {"accepting_responses": False},
        format="json",
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    form.refresh_from_db()
    assert form.accepting_responses is (actor not in CAN_UPDATE)


def test_api_forms_toggle_accepting_reopen_keeps_the_draft_untouched():
    """Toggling does not change the draft revision nor the unpublished changes flag."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "editor")], accepting_responses=False, has_unpublished_changes=False
    )
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(
        f"/api/v1.0/forms/{form.id}/toggle-accepting/",
        {"accepting_responses": True},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["accepting_responses"] is True
    form.refresh_from_db()
    assert (form.draft_revision, form.has_unpublished_changes) == (0, False)


def test_api_forms_toggle_accepting_invalid():
    """The value is required."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "editor")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/toggle-accepting/", {}, format="json")

    assert response.status_code == 400
