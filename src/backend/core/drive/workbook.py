"""Build the responses spreadsheet written to Drive: a "Responses" sheet and an "About" sheet."""

from datetime import datetime
from io import BytesIO

from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext as _

from odf.opendocument import OpenDocumentSpreadsheet
from odf.table import Table, TableCell, TableRow
from odf.text import P
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from core.exports import iter_safe_table

MIMETYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "ods": "application/vnd.oasis.opendocument.spreadsheet",
}
# Index of the "Submitted at" column of `iter_table`.
SUBMITTED_AT = 1


def iter_rows(form, tz):
    """The table of responses, with the submission dates as naive dates in the timezone `tz`."""
    for index, row in enumerate(iter_safe_table(form)):
        if index:  # not the header
            submitted_at = datetime.fromisoformat(row[SUBMITTED_AT])
            row[SUBMITTED_AT] = submitted_at.astimezone(tz).replace(tzinfo=None)
        yield row


def about_rows(form):
    """What the "About" sheet says: the form, its links, and that the file is overwritten."""
    domain = settings.EMAIL_URL_APP or ""
    return [
        [_("Form"), form.title],
        [_("Respond link"), f"{domain}/f/{form.slug}"],
        [_("Responses in Forms"), f"{domain}/forms/{form.id}/responses"],
        [_("Last update"), timezone.now().isoformat(timespec="seconds")],
        [
            _("Warning"),
            _(
                "This file is managed by Forms: the Responses sheet is rewritten after each "
                "response, your changes to it will be overwritten."
            ),
        ],
    ]


def build_xlsx(form, tz):
    """XLSX, written row by row: bold frozen header, filters, real dates."""
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(_("Responses"))
    sheet.freeze_panes = "A2"
    sheet.column_dimensions["B"].width = 20
    rows = iter_rows(form, tz)
    header = next(rows)
    cells = [WriteOnlyCell(sheet, value=value) for value in header]
    for cell in cells:
        cell.font = Font(bold=True)
    sheet.append(cells)
    count = 1
    for row in rows:
        date = WriteOnlyCell(sheet, value=row[SUBMITTED_AT])
        date.number_format = "yyyy-mm-dd hh:mm"
        row[SUBMITTED_AT] = date
        sheet.append(row)
        count += 1
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(header))}{count}"

    about = workbook.create_sheet(_("About"))
    about.column_dimensions["A"].width = 20
    about.column_dimensions["B"].width = 80
    for row in about_rows(form):
        about.append(row)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _ods_cell(value):
    """An ODS cell of the right type."""
    if isinstance(value, bool):
        value = str(value)
    if isinstance(value, (int, float)):
        return TableCell(valuetype="float", value=value)
    if isinstance(value, datetime):
        cell = TableCell(valuetype="date", datevalue=value.isoformat(timespec="seconds"))
        cell.addElement(P(text=value.strftime("%Y-%m-%d %H:%M")))
        return cell
    cell = TableCell(valuetype="string")
    cell.addElement(P(text=str(value)))
    return cell


def _ods_table(name, rows):
    table = Table(name=name)
    for row in rows:
        table_row = TableRow()
        for value in row:
            table_row.addElement(_ods_cell(value))
        table.addElement(table_row)
    return table


def build_ods(form, tz):
    """ODS."""
    document = OpenDocumentSpreadsheet()
    document.spreadsheet.addElement(_ods_table(_("Responses"), iter_rows(form, tz)))
    document.spreadsheet.addElement(_ods_table(_("About"), about_rows(form)))
    output = BytesIO()
    document.write(output)
    return output.getvalue()


def build_workbook(form, file_format, tz):
    """The file content of the spreadsheet of the form, in the format of its link."""
    builder = build_ods if file_format == "ods" else build_xlsx
    return builder(form, tz)
