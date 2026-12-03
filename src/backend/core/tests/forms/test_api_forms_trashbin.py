"""Test the trashbin of the forms API."""

from datetime import timedelta

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from core import factories, models

pytestmark = pytest.mark.django_db


def test_api_forms_trashbin_anonymous():
    """Anonymous users have no trashbin."""
    assert APIClient().get("/api/v1.0/forms/trashbin/").status_code == 401


def test_api_forms_trashbin_only_owned_recently_deleted_forms():
    """The trashbin lists the trashed forms the user owns, within the cutoff."""
    user = factories.UserFactory()
    owned = factories.FormFactory(users=[(user, "owner")])
    owned.soft_delete()
    administered = factories.FormFactory(users=[(user, "administrator")])
    administered.soft_delete()
    expired = factories.FormFactory(users=[(user, "owner")])
    expired.soft_delete()
    models.Form.objects.filter(pk=expired.pk).update(deleted_at=timezone.now() - timedelta(days=31))
    purged = factories.FormFactory(users=[(user, "owner")])
    purged.soft_delete()
    purged.hard_delete()
    factories.FormFactory(users=[(user, "owner")])  # not trashed
    other = factories.FormFactory()
    other.soft_delete()

    client = APIClient()
    client.force_authenticate(user)
    response = client.get("/api/v1.0/forms/trashbin/")

    assert response.status_code == 200
    results = response.json()["results"]
    assert [item["id"] for item in results] == [str(owned.id)]
    assert results[0]["deleted_at"] is not None
    assert results[0]["abilities"]["restore"] is True
