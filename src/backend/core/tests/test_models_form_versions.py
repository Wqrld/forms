"""Unit tests for the FormVersion model."""

from django.core.exceptions import ValidationError

import pytest

from core import factories

pytestmark = pytest.mark.django_db


def test_models_form_versions_str():
    """The str representation shows the form and the number."""
    form = factories.FormFactory(title="Lunch")

    assert str(factories.FormVersionFactory(form=form, number=3)) == "Lunch v3"


def test_models_form_versions_number_unique_per_form():
    """Numbers are unique within a form but not across forms."""
    version = factories.FormVersionFactory(number=1)

    factories.FormVersionFactory(number=1)
    with pytest.raises(ValidationError):
        factories.FormVersionFactory(form=version.form, number=1)


def test_models_form_versions_immutable():
    """A published version cannot be saved again."""
    version = factories.FormVersionFactory()
    version.schema = {"title": "tampered"}

    with pytest.raises(RuntimeError, match="cannot be modified"):
        version.save()


def test_models_form_versions_published_by_kept_when_user_deleted():
    """Deleting the publisher keeps the version."""
    publisher = factories.UserFactory()
    version = factories.FormVersionFactory(published_by=publisher)

    publisher.delete()

    version.refresh_from_db()
    assert version.published_by is None
