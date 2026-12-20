"""Export the current revit_bbs_review rows for review, never for fabrication."""
import csv
from io import StringIO
import re
from unicodedata import normalize


_SOURCE = ("document", "revision", "status", "write_allowed")
_ROW = ("mark", "element_id", "host_id", "host_mark", "level", "role", "grade", "shape",
        "diameter_mm", "quantity", "unit_mm", "bends", "hooks", "profile", "length_mm",
        "mass_kg", "cut_mm")
_DECIMAL = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?")


def _cell(field, value):
    if field in ("quantity", "bends", "hooks", "cut_mm"):
        minimum = 0 if field in ("bends", "hooks") else 1
        if type(value) is not int or value < minimum:
            raise ValueError(f"BBS_CSV_INVALID_COUNT {field}")
        return value

    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError(f"BBS_CSV_INVALID_TEXT {field}")
    # CSV quoting alone cannot prevent formula evaluation. Reject unsafe cells
    # instead of prefixing an apostrophe that would change the source code or ID.
    if normalize("NFKC", value).lstrip().startswith(("=", "+", "-", "@")):
        raise ValueError(f"BBS_CSV_UNSAFE_CELL {field}")
    if field in ("element_id", "host_id") and not re.fullmatch(r"[1-9][0-9]*", value):
        raise ValueError(f"BBS_CSV_INVALID_ID {field}")
    if field in ("diameter_mm", "unit_mm", "length_mm", "mass_kg") and not _DECIMAL.fullmatch(value):
        raise ValueError(f"BBS_CSV_INVALID_DECIMAL {field}")
    return value


def build(result: dict) -> bytes:
    """Write one record per Mark. Import codes and IDs as text in spreadsheets."""
    if (result.get("status") != "review_required" or result.get("write_allowed") is not False
            or result.get("approved", False) is not False):
        raise ValueError("EXPECTED_DRAFT_BBS")
    rows = result.get("rows")
    if not isinstance(rows, list) or not rows:
        raise ValueError("BBS_CSV_MISSING_ROWS")

    source = (_cell("document", result.get("document")), _cell("revision", result.get("revision")),
              result["status"], "false")
    buf = StringIO(newline="")
    writer = csv.writer(buf, quoting=csv.QUOTE_NONNUMERIC, lineterminator="\r\n")
    writer.writerow(_SOURCE + _ROW)
    marks, elements = set(), set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("BBS_CSV_INVALID_ROW")
        values = [_cell(field, row.get(field)) for field in _ROW]
        mark = row["mark"].lower()
        if mark in marks or row["element_id"] in elements:
            raise ValueError("BBS_MARK_OR_ID")
        marks.add(mark)
        elements.add(row["element_id"])
        writer.writerow((*source, *values))
    return buf.getvalue().encode("utf-8-sig")
