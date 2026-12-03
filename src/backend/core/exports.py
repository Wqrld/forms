"""Export the responses of a form as CSV, XLSX or ODS files."""

import csv
from io import BytesIO, StringIO

from django.utils.translation import gettext as _

from odf.opendocument import OpenDocumentSpreadsheet
from odf.table import Table, TableCell, TableRow
from odf.text import P
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE

from core.responses import iter_table

# Cells starting with these characters would be evaluated as formulas by spreadsheets.
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value):
    """Neutralise a text cell: no formula, no character that a file format cannot hold."""
    if not isinstance(value, str):
        return value
    value = ILLEGAL_CHARACTERS_RE.sub("", value)
    return f"'{value}" if value.startswith(FORMULA_PREFIXES) else value


def iter_safe_table(form):
    """Yield the rows of the table of responses, with safe cells."""
    for row in iter_table(form):
        yield [safe_cell(value) for value in row]


def write_csv(form):
    """CSV with a BOM, so that Excel detects UTF-8."""
    output = StringIO()
    csv.writer(output).writerows(iter_safe_table(form))
    return b"\xef\xbb\xbf" + output.getvalue().encode()


def write_xlsx(form):
    """XLSX, written row by row to keep the memory low."""
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(_("Responses"))
    for row in iter_safe_table(form):
        sheet.append(row)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def write_ods(form):
    """ODS."""
    document = OpenDocumentSpreadsheet()
    table = Table(name=_("Responses"))
    for row in iter_safe_table(form):
        table_row = TableRow()
        for value in row:
            if isinstance(value, (int, float)):
                cell = TableCell(valuetype="float", value=value)
            else:
                cell = TableCell(valuetype="string")
                cell.addElement(P(text=value))
            table_row.addElement(cell)
        table.addElement(table_row)
    document.spreadsheet.addElement(table)
    output = BytesIO()
    document.write(output)
    return output.getvalue()


# Format -> (writer, content type)
FORMATS = {
    "csv": (write_csv, "text/csv; charset=utf-8"),
    "xlsx": (
        write_xlsx,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
    "ods": (write_ods, "application/vnd.oasis.opendocument.spreadsheet"),
}
