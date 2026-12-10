"""Test the submission of the number, rating and time questions, up to summary and export."""

from io import BytesIO

import pytest
from openpyxl import load_workbook
from rest_framework.test import APIClient

from core import factories
from core.tests.utils.actors import get_client

from .conftest import submit

pytestmark = pytest.mark.django_db


@pytest.fixture(name="everyday")
def everyday_fixture():
    """A published public form with a number, a rating and a time question."""
    form = factories.FormFactory(response_reach="public")
    questions = {
        "number": factories.QuestionFactory(
            form=form, type="number", title="Guests", config={"min": 0, "max": 20, "decimals": 0}
        ),
        "rating": factories.QuestionFactory(
            form=form, type="rating", title="Rating", config={"max": 5}
        ),
        "time": factories.QuestionFactory(
            form=form, type="time", title="Arrival", config={"min": "08:00", "max": "20:00"}
        ),
    }
    form.publish(form.creator)
    form.ids = {key: str(question.id) for key, question in questions.items()}
    return form


def test_api_public_forms_submit_everyday_types_valid(everyday):
    """Valid answers are stored as JSON numbers and strings."""
    ids = everyday.ids

    response = submit(
        APIClient(), everyday, {ids["number"]: 4, ids["rating"]: 5, ids["time"]: "09:30"}
    )

    assert response.status_code == 201
    assert everyday.responses.get().answers == {
        ids["number"]: 4,
        ids["rating"]: 5,
        ids["time"]: "09:30",
    }


@pytest.mark.parametrize(
    "key,value",
    [
        ("number", "4"),
        ("number", [4]),
        ("number", {"a": 1}),
        ("number", True),
        ("number", 4.5),
        ("number", 21),
        ("rating", "5"),
        ("rating", [5]),
        ("rating", {"a": 1}),
        ("rating", 4.5),
        ("rating", 0),
        ("time", 930),
        ("time", ["09:30"]),
        ("time", {"a": 1}),
        ("time", "7:30"),
        ("time", "21:00"),
    ],
)
def test_api_public_forms_submit_everyday_types_invalid(everyday, key, value):
    """Wrong JSON types and out of range values give a 400 with a code, never a 500."""
    response = submit(APIClient(), everyday, {everyday.ids[key]: value})

    assert response.status_code == 400
    assert response.json()["errors"][0]["attr"] == f"answers.{everyday.ids[key]}"
    assert not everyday.responses.exists()


def test_api_public_forms_submit_everyday_types_schema_snapshot(everyday):
    """The published version snapshots the config of the three types."""
    schema = {q["type"]: q for q in everyday.current_version.schema["questions"]}

    assert schema["number"]["config"] == {"min": 0, "max": 20, "step": None, "decimals": 0}
    assert schema["rating"]["config"] == {"max": 5}
    assert schema["time"]["config"] == {"min": "08:00", "max": "20:00"}


def test_api_public_forms_everyday_types_summary_and_export(everyday):
    """The summary has totals and the XLSX export numeric cells."""
    ids = everyday.ids
    for number, rating, time in ((3, 4, "09:00"), (2.0, 5, "09:00"), (10, 3, "10:15")):
        submit(
            APIClient(), everyday, {ids["number"]: number, ids["rating"]: rating, ids["time"]: time}
        )
    client = get_client("owner", everyday)

    summary = client.get(f"/api/v1.0/forms/{everyday.id}/responses/summary/").json()
    by_type = {q["type"]: q for q in summary["questions"]}
    export = client.post(
        f"/api/v1.0/forms/{everyday.id}/exports/", {"format": "xlsx"}, format="json"
    )

    assert by_type["number"]["sum"] == 15
    assert by_type["number"]["average"] == 5
    assert (by_type["number"]["min"], by_type["number"]["max"]) == (2, 10)
    assert by_type["rating"]["average"] == 4
    assert by_type["rating"]["distribution"]["5"] == 1
    assert by_type["time"]["times"][0] == {"value": "09:00", "count": 2}
    rows = list(load_workbook(BytesIO(export.content)).active.values)
    assert rows[0][3:] == ("Guests", "Rating", "Arrival")
    assert rows[1][3:] == (3, 4, "09:00")
