"""Test the keys of questions (`?p.<key>=…`) and the hidden fields of forms."""

import importlib

from django.apps import apps

import pytest
from pydantic import ValidationError as PydanticValidationError
from rest_framework.test import APIClient

from core import factories, models
from core.keys import generate_key
from core.tests.utils.actors import ACTORS, CAN_UPDATE, expected_status, get_client

pytestmark = pytest.mark.django_db


def _setup(role="editor"):
    user = factories.UserFactory()
    form = factories.FormFactory(users=[(user, role)])
    client = APIClient()
    client.force_authenticate(user)
    return form, client


@pytest.mark.parametrize(
    ("title", "taken", "expected"),
    [
        ("Your e-mail", (), "your_e_mail"),
        ("Où habitez-vous ?", (), "ou_habitez_vous"),
        ("", (), "question"),
        ("???", (), "question"),
        ("City", ("city",), "city_2"),
        ("City", ("city", "city_2"), "city_3"),
        ("x" * 100, (), "x" * 64),
        ("x" * 100, ("x" * 64,), "x" * 62 + "_2"),
    ],
)
def test_keys_generate_key(title, taken, expected):
    """Keys are unaccented slugs with `_`, made unique by a numeric suffix, at most 64 long."""
    assert generate_key(title, set(taken)) == expected


def test_models_questions_key_generated_on_create():
    """An answerable question gets a key from its title, unique in its form."""
    form = factories.FormFactory()
    first = factories.QuestionFactory(form=form, title="City")
    second = factories.QuestionFactory(form=form, title="City")
    other = factories.QuestionFactory(title="City")
    block = factories.QuestionFactory(form=form, type="text_block", title="Part one")

    assert (first.key, second.key, other.key) == ("city", "city_2", "city")
    assert block.key is None


def test_models_questions_key_stable_when_title_changes():
    """Renaming a question keeps its key."""
    question = factories.QuestionFactory(title="City")
    question.title = "Town"
    question.save()

    assert question.key == "city"


def test_models_questions_key_in_published_schema():
    """The published version freezes the keys, and restoring it keeps them."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="City")
    form.publish(form.creator)

    assert form.current_version.schema["questions"][0]["key"] == "city"
    question.key = "town"
    question.save()
    form.discard_changes()
    assert form.questions.get().key == "city"


def test_models_questions_restore_version_without_keys():
    """A version published before keys existed gets keys when restored."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form, title="City")
    form.publish(form.creator)
    version = form.current_version
    for item in version.schema["questions"]:
        item.pop("key")
    models.FormVersion.objects.filter(pk=version.pk).update(schema=version.schema)
    version.refresh_from_db()

    form.restore_version(version)

    assert form.questions.get().key == "city"
    form.refresh_from_db()
    assert form.has_unpublished_changes is False


def test_models_forms_duplicate_keeps_keys():
    """A duplicated form keeps the keys and the hidden fields."""
    form = factories.FormFactory()
    factories.QuestionFactory(form=form, title="City")
    form.settings.hidden_fields = ["source"]
    form.save()

    copy = form.duplicate(form.creator)

    assert copy.questions.get().key == "city"
    assert copy.settings.hidden_fields == ["source"]


def test_api_questions_key_in_payload_and_duplicate():
    """The key is read and written through the API; a duplicate gets a free key."""
    form, client = _setup()

    created = client.post(
        f"/api/v1.0/forms/{form.id}/questions/",
        {"type": "short_text", "title": "City"},
        format="json",
    ).json()
    copy = client.post(f"/api/v1.0/forms/{form.id}/questions/{created['id']}/duplicate/").json()

    assert (created["key"], copy["key"]) == ("city", "city_2")


@pytest.mark.parametrize("actor", ACTORS)
def test_api_questions_key_update_matrix(actor):
    """Who can edit questions can edit their key."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="City")
    client = get_client(actor, form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"key": "town"}, format="json"
    )

    assert response.status_code == expected_status(actor, CAN_UPDATE)
    question.refresh_from_db()
    assert question.key == ("town" if actor in CAN_UPDATE else "city")


def test_api_questions_key_update_taken():
    """A key used by another question of the form is rejected, one of another form is fine."""
    form, client = _setup()
    factories.QuestionFactory(form=form, title="City")
    question = factories.QuestionFactory(form=form, title="Age")
    factories.QuestionFactory(title="Elsewhere", key="elsewhere")
    url = f"/api/v1.0/forms/{form.id}/questions/{question.id}/"

    taken = client.patch(url, {"key": "city"}, format="json")
    same = client.patch(url, {"key": "age"}, format="json")
    elsewhere = client.patch(url, {"key": "elsewhere"}, format="json")

    assert taken.status_code == 400
    assert taken.json()["errors"][0]["code"] == "key_taken"
    assert (same.status_code, elsewhere.status_code) == (200, 200)


@pytest.mark.parametrize("key", ["City", "a b", "é", "-a", "_a", "a" * 65, ""])
def test_api_questions_key_update_invalid(key):
    """Keys are lowercase slugs of at most 64 characters."""
    form, client = _setup()
    question = factories.QuestionFactory(form=form, title="City")

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"key": key}, format="json"
    )

    assert response.status_code == 400
    question.refresh_from_db()
    assert question.key == "city"


def test_api_questions_key_create_taken():
    """A key given on creation must be free too."""
    form, client = _setup()
    factories.QuestionFactory(form=form, title="City")

    response = client.post(
        f"/api/v1.0/forms/{form.id}/questions/",
        {"type": "short_text", "key": "city"},
        format="json",
    )

    assert response.status_code == 400


def test_api_forms_settings_hidden_fields_published():
    """Hidden fields are set in the settings and published with the version."""
    form, client = _setup()
    form.settings.hidden_fields = []
    factories.QuestionFactory(form=form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/",
        {"settings": {"hidden_fields": ["source", "utm_campaign"]}},
        format="json",
        HTTP_IF_MATCH=str(models.Form.objects.get(pk=form.pk).draft_revision),
    )
    form.refresh_from_db()
    form.publish(form.creator)

    assert response.status_code == 200
    assert response.json()["settings"]["hidden_fields"] == ["source", "utm_campaign"]
    assert form.current_version.schema["settings"]["hidden_fields"] == ["source", "utm_campaign"]


@pytest.mark.parametrize(
    "keys",
    [["Source"], ["a b"], ["a", "a"], [f"k{n}" for n in range(21)], ["a" * 65], [""]],
)
def test_models_forms_settings_hidden_fields_invalid(keys):
    """Keys are lowercase slugs, unique, at most 64 characters, at most 20 of them."""
    with pytest.raises(PydanticValidationError):
        models.FormSettings(hidden_fields=keys)


def test_models_forms_settings_hidden_fields_limit_ok():
    """20 keys are fine."""
    keys = [f"k{n}" for n in range(20)]

    assert models.FormSettings(hidden_fields=keys).hidden_fields == keys


def test_migration_backfill_question_keys():
    """The backfill gives answerable questions a unique key per form, in position order."""
    migration = importlib.import_module("core.migrations.0007_question_key_hidden_values")
    form = factories.FormFactory()
    other = factories.FormFactory()
    questions = [
        factories.QuestionFactory(form=form, title="City"),
        factories.QuestionFactory(form=form, title="City"),
        factories.QuestionFactory(form=form, type="text_block", title="Part"),
        factories.QuestionFactory(form=other, title="City"),
    ]
    models.Question.objects.update(key=None)

    migration.backfill_question_keys(apps, None)

    keys = [models.Question.objects.get(pk=q.pk).key for q in questions]
    assert keys == ["city", "city_2", None, "city"]


def test_api_questions_update_placeholder_key_follows_first_title():
    """A key generated from an empty title is replaced by one from the first real title."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="")
    factories.QuestionFactory(form=form, title="Email")
    assert question.key == "question"
    client = get_client("owner", form)
    url = f"/api/v1.0/forms/{form.id}/questions/{question.id}/"

    assert client.patch(url, {"title": "Email"}, format="json").json()["key"] == "email_2"
    assert client.patch(url, {"title": "Email address"}, format="json").json()["key"] == "email_2"


def test_api_questions_update_placeholder_key_kept_when_published():
    """A placeholder key frozen by a published version does not change."""
    form = factories.FormFactory()
    question = factories.QuestionFactory(form=form, title="")
    form.publish(form.creator)
    client = get_client("owner", form)

    response = client.patch(
        f"/api/v1.0/forms/{form.id}/questions/{question.id}/", {"title": "City"}, format="json"
    )

    assert response.json()["key"] == "question"
