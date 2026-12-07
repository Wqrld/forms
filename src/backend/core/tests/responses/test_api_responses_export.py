"""Test the export of the responses of the forms API."""

import csv
from io import BytesIO, StringIO
from unittest import mock

import pytest
from odf.opendocument import load
from odf.table import TableRow
from odf.teletype import extractText
from openpyxl import load_workbook
from rest_framework.throttling import SimpleRateThrottle

from core import factories, models
from core.tests.utils.actors import (
    ACTORS,
    CAN_LIST_RESPONSES,
    expected_status,
    get_client,
)

pytestmark = pytest.mark.django_db


def export(client, form, export_format):
    """Request an export of the form."""
    return client.post(
        f"/api/v1.0/forms/{form.id}/exports/", {"format": export_format}, format="json"
    )


def read_csv(response):
    """Rows of a CSV export."""
    assert response.content.startswith(b"\xef\xbb\xbf")
    return list(csv.reader(StringIO(response.content.decode("utf-8-sig"))))


@pytest.mark.parametrize("actor", ACTORS)
def test_api_responses_export_matrix(actor, form):
    """Only the users with an explicit access can export the responses."""
    client = get_client(actor, form)

    response = export(client, form, "csv")

    assert response.status_code == expected_status(actor, CAN_LIST_RESPONSES, success=200)


def test_api_responses_export_csv(form):
    """A CSV has a row per response, oldest first, with readable values."""
    client = get_client("owner", form)

    response = export(client, form, "csv")

    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="poll.csv"'
    header, first, second = read_csv(response)
    assert header == ["#", "Submitted at", "Email", "Name", "Mood"]
    assert [first[0], first[2:]] == ["1", ["ann@example.org", "Ann", "4"]]
    assert [second[0], second[2:]] == ["2", ["", "Bob", "2"]]


def test_api_responses_export_xlsx(form):
    """An XLSX export keeps the numbers as numbers."""
    client = get_client("owner", form)

    response = export(client, form, "xlsx")

    assert response.status_code == 200
    rows = list(load_workbook(BytesIO(response.content)).active.values)
    assert rows[0][3:] == ("Name", "Mood")
    assert rows[1][3:] == ("Ann", 4)


def test_api_responses_export_ods(form):
    """An ODS export has a row per response."""
    client = get_client("owner", form)

    response = export(client, form, "ods")

    assert response.status_code == 200
    rows = load(BytesIO(response.content)).getElementsByType(TableRow)
    assert len(rows) == 3
    assert "Ann" in extractText(rows[1])


def test_api_responses_export_unknown_format(form):
    """Only the known formats can be exported."""
    client = get_client("owner", form)

    assert export(client, form, "pdf").status_code == 400


def test_api_responses_export_union_of_the_versions(form):
    """Columns are the questions of all the versions, deleted ones last."""
    form.questions.filter(id=form.name_id).delete()
    new = factories.QuestionFactory(form=form, title="City")
    form.mark_draft_changed()
    form.publish(form.creator)
    factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        number=3,
        answers={str(new.id): "Paris", form.scale_id: 5},
    )
    client = get_client("owner", form)

    header, first, _second, third = read_csv(export(client, form, "csv"))

    assert header[3:] == ["Mood", "City", "Name (deleted)"]
    assert first[3:] == ["4", "", "Ann"]
    assert third[3:] == ["5", "Paris", ""]


def test_api_responses_export_neutralises_formulas_and_control_characters(form):
    """Answers cannot be evaluated as formulas, nor break the files."""
    form.responses.filter(number=2).update(
        answers={form.name_id: '=HYPERLINK("http://example.org")', form.scale_id: 1}
    )
    form.responses.filter(number=1).update(answers={form.name_id: "a\x0bb\x1fc"})
    client = get_client("owner", form)

    csv_rows = read_csv(export(client, form, "csv"))
    xlsx_rows = list(load_workbook(BytesIO(export(client, form, "xlsx").content)).active.values)

    assert csv_rows[2][3] == '\'=HYPERLINK("http://example.org")'
    assert csv_rows[1][3] == "abc"
    assert xlsx_rows[2][3] == '\'=HYPERLINK("http://example.org")'
    assert export(client, form, "ods").status_code == 200


def test_api_responses_export_without_published_version():
    """A form never published has an empty export."""
    form = factories.FormFactory()
    client = get_client("owner", form)

    assert read_csv(export(client, form, "csv")) == [["#", "Submitted at", "Email"]]


def test_api_responses_export_throttled(form):
    """Exports are limited per user."""
    client = get_client("owner", form)

    with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"export": "2/hour"}):
        statuses = [export(client, form, "csv").status_code for _ in range(3)]

    assert statuses == [200, 200, 429]


def test_api_responses_export_hidden_fields_columns(form):
    """Hidden fields follow the question columns, as the union over the versions."""
    models.Response.objects.filter(number=1).update(hidden_values={"source": "newsletter"})
    form.settings.hidden_fields = ["source", "campaign"]
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    factories.ResponseFactory(
        form=form,
        form_version=form.current_version,
        number=3,
        answers={form.name_id: "Cy"},
        hidden_values={"campaign": "spring", "removed": "x"},
    )
    form.settings.hidden_fields = ["campaign"]
    form.save()
    form.mark_draft_changed()
    form.publish(form.creator)
    client = get_client("owner", form)

    header, first, second, third = read_csv(export(client, form, "csv"))

    assert header == ["#", "Submitted at", "Email", "Name", "Mood", "campaign", "source"]
    assert first[5:] == ["", "newsletter"]
    assert second[5:] == ["", ""]
    assert third[5:] == ["spring", ""]
