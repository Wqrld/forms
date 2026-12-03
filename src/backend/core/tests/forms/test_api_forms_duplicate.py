"""Test the duplication of a form of the forms API."""

import pytest
from rest_framework.test import APIClient

from core import factories, models
from core.tests.utils.actors import ACTORS, CAN_DUPLICATE, expected_status, get_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("actor", ACTORS)
def test_api_forms_duplicate_matrix(actor):
    """Logged in users who can see a form can copy it."""
    form = factories.FormFactory()
    client = get_client(actor, form)

    response = client.post(f"/api/v1.0/forms/{form.id}/duplicate/")

    assert response.status_code == expected_status(actor, CAN_DUPLICATE, 201)
    assert models.Form.objects.count() == (2 if actor in CAN_DUPLICATE else 1)


def test_api_forms_duplicate_content():
    """The copy gets the draft (not the accesses, versions nor responses) and a new owner."""
    user = factories.UserFactory()
    form = factories.FormFactory(
        title="Poll", link_reach="public", response_reach="authenticated", users=[(user, "reader")]
    )
    form.settings = models.FormSettings(privacy_notice="Notice")
    form.save()
    factories.FormAccessFactory(form=form)
    question = factories.SingleChoiceQuestionFactory(form=form, position=0, title="Pick")
    factories.QuestionFactory(form=form, position=1, title="Name")
    form.publish(form.creator)
    client = APIClient()
    client.force_authenticate(user)

    response = client.post(f"/api/v1.0/forms/{form.id}/duplicate/")

    assert response.status_code == 201
    copy = models.Form.objects.get(pk=response.json()["id"])
    assert copy.pk != form.pk
    assert copy.title == "Copy of Poll"
    assert copy.creator == user
    assert copy.duplicated_from == form
    assert copy.settings.privacy_notice == "Notice"
    assert copy.response_reach == "authenticated"
    assert copy.link_reach == "restricted"
    assert copy.status == "draft"
    assert copy.current_version is None
    assert not copy.versions.exists()
    assert list(copy.accesses.values_list("user", "role")) == [(user.pk, "owner")]
    copied = list(copy.questions.all())
    assert [(q.title, q.type, q.config) for q in copied] == [
        ("Pick", "single_choice", question.config),
        ("Name", "short_text", {}),
    ]
    assert not {q.pk for q in copied} & set(form.questions.values_list("pk", flat=True))
    content = response.json()
    assert content["user_role"] == "owner"
    assert [q["title"] for q in content["questions"]] == ["Pick", "Name"]


def test_api_forms_duplicate_trashed():
    """A trashed form cannot be duplicated."""
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, "owner")])
    form.soft_delete()
    client = APIClient()
    client.force_authenticate(user)

    assert client.post(f"/api/v1.0/forms/{form.id}/duplicate/").status_code == 403
