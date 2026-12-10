"""Test the responses spreadsheet files (core.drive.workbook)."""

import zoneinfo
from datetime import datetime
from datetime import timezone as dt_timezone
from io import BytesIO

import pytest
from odf.opendocument import load as load_ods
from odf.table import Table
from openpyxl import load_workbook

from core import factories
from core.drive.workbook import build_workbook

pytestmark = pytest.mark.django_db


def test_drive_workbook_xlsx(form):
    """Responses (bold frozen header, filter, dates in the timezone of the owner) and About."""
    response = form.responses.get()
    response.submitted_at = datetime(2026, 11, 8, 13, 3, tzinfo=dt_timezone.utc)
    response.answers = {form.name_id: "=HYPERLINK(1)"}
    response.save()

    content = build_workbook(form, "xlsx", zoneinfo.ZoneInfo("Europe/Paris"))

    workbook = load_workbook(BytesIO(content))
    assert workbook.sheetnames == ["Responses", "About"]
    sheet = workbook["Responses"]
    assert sheet.freeze_panes == "A2"
    assert sheet.auto_filter.ref == "A1:D2"
    assert sheet["A1"].font.bold
    assert sheet["B2"].value == datetime(2026, 11, 8, 14, 3)
    assert sheet["D2"].value == "'=HYPERLINK(1)"
    about = dict(workbook["About"].iter_rows(values_only=True))
    assert about["Form"] == "Poll"
    assert about["Respond link"].endswith(f"/f/{form.slug}")


def test_drive_workbook_ods(form):
    """The OpenDocument file has the same two sheets."""
    content = build_workbook(form, "ods", zoneinfo.ZoneInfo("UTC"))

    tables = load_ods(BytesIO(content)).spreadsheet.getElementsByType(Table)
    assert [table.getAttribute("name") for table in tables] == ["Responses", "About"]


def test_drive_workbook_without_responses():
    """A form never published nor answered gives a header only."""
    content = build_workbook(factories.FormFactory(), "xlsx", zoneinfo.ZoneInfo("UTC"))

    rows = list(load_workbook(BytesIO(content))["Responses"].values)
    assert rows == [("#", "Submitted at", "Email")]
