"""Test the edit link configuration of a form in the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import ACTORS, CAN_MANAGE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_link_configuration_matrix(actor):
    """Only administrators and owners can configure the edit link."""
    form = factories.FormFactory(link_reach="restricted", link_role="reader")
    client = get_client(actor, form)
    # The actor may have set the link itself (link actors): start from a known state.
    form.refresh_from_db()
    before = (form.link_reach, form.link_role)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/link-configuration/",
        {"link_reach": "authenticated", "link_role": "editor"},
        format="json",
    )

    assert response.status_code == expected_status(actor, CAN_MANAGE)
    form.refresh_from_db()
    if actor in CAN_MANAGE:
        assert response.json() == {"link_reach": "authenticated", "link_role": "editor"}
        assert (form.link_reach, form.link_role) == ("authenticated", "editor")
    else:
        assert (form.link_reach, form.link_role) == before


@pytest.mark.parametrize("reach", ["public", "authenticated"])
@pytest.mark.parametrize("role", ["reader", "editor"])
def test_api_forms_link_configuration_valid_combinations(reach, role):
    """Every reach other than restricted accepts a reader or editor role."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    client = APIClient()
    client.force_authenticate(user)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/link-configuration/",
        {"link_reach": reach, "link_role": role},
        format="json",
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert (form.link_reach, form.link_role) == (reach, role)
    assert response.json() == {"link_reach": reach, "link_role": role}


def test_api_forms_link_configuration_restricted_keeps_response_reach():
    """Making the edit link restricted does not touch who can respond."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        users=[(user, "administrator")],
        link_reach="public",
        link_role="editor",
        response_reach="public",
    )
    client = APIClient()
    client.force_authenticate(user)

    response = client.put(
        f"/api/v1.0/forms/{form.id}/link-configuration/",
        {"link_reach": "restricted"},
        format="json",
    )

    assert response.status_code == 200
    form.refresh_from_db()
    assert form.link_reach == "restricted"
    assert form.response_reach == "public"
    assert response.json()["link_reach"] == "restricted"


@pytest.mark.parametrize(
    "payload,field",
    [
        ({}, "link_reach"),
        ({"link_reach": "unknown", "link_role": "reader"}, "link_reach"),
        ({"link_reach": "public"}, "link_role"),
        ({"link_reach": "public", "link_role": None}, "link_role"),
        ({"link_reach": "public", "link_role": "owner"}, "link_role"),
        ({"link_reach": "authenticated", "link_role": "administrator"}, "link_role"),
        ({"link_reach": "restricted", "link_role": "editor"}, "link_role"),
    ],
)
def test_api_forms_link_configuration_invalid(payload, field):
    """Invalid reach or role combinations are rejected and change nothing."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")], link_reach="public", link_role="reader")
    client = APIClient()
    client.force_authenticate(user)

    response = client.put(f"/api/v1.0/forms/{form.id}/link-configuration/", payload, format="json")

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == field
    form.refresh_from_db()
    assert (form.link_reach, form.link_role) == ("public", "reader")


def test_api_forms_link_configuration_deleted_form():
    """The owner of a trashed form cannot configure its link; strangers do not see it."""
    owner = factories.UserFactory()
    form = factories.FormFactory(users=[(owner, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(owner)
    url = f"/api/v1.0/forms/{form.id}/link-configuration/"
    payload = {"link_reach": "public", "link_role": "reader"}

    assert client.put(url, payload, format="json").status_code == 403

    stranger = APIClient()
    stranger.force_authenticate(factories.UserFactory())
    assert stranger.put(url, payload, format="json").status_code == 404
    form.refresh_from_db()
    assert form.link_reach == "restricted"


def test_api_forms_link_configuration_serialized_on_retrieve():
    """The form exposes its link reach and role, and the options to the managers."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")], link_reach="public", link_role="editor")
    client = APIClient()
    client.force_authenticate(user)

    data = client.get(f"/api/v1.0/forms/{form.id}/").json()

    assert (data["link_reach"], data["link_role"]) == ("public", "editor")
    assert data["abilities"]["link_configuration"] is True
    assert "public" in data["abilities"]["link_select_options"]
