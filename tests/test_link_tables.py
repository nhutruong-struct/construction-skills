"""Paired spreadsheet extracts for the synthetic 4D/5D review."""
from copy import deepcopy
import csv
from datetime import datetime
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

from servers.link_tables import BOQ_COLUMNS, WBS_COLUMNS, apply_tables, build_tables


ROOT = Path(__file__).resolve().parents[1] / "examples" / "link"
HAS_XLSX = bool(find_spec("openpyxl") and find_spec("defusedxml"))


def _sources():
    return {name: json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))
            for name in ("model", "schedule", "boq", "mapping")}


def _csv_rows(data):
    return list(csv.DictReader(StringIO(data.decode("utf-8-sig"), newline="")))


def _csv_bytes(rows, fields=WBS_COLUMNS):
    buf = StringIO(newline="")
    writer = csv.DictWriter(buf, fields)
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _edit_sheet(data, edit):
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(data))
    result = BytesIO()
    try:
        edit(book.active)
        book.save(result)
    finally:
        book.close()
    return result.getvalue()


class LinkWbsTests(unittest.TestCase):
    def setUp(self):
        self.source = _sources()
        self.wbs = (ROOT / "wbs.csv").read_bytes()
        self.boq = (ROOT / "boq.xlsx").read_bytes()

    def test_wbs_scope_revision_and_calendar_binding(self):
        for field in ("stage", "project", "scope", "source", "revision", "data_date",
                      "calendar_id", "baseline_id"):
            with self.subTest(field=field):
                rows = _csv_rows(self.wbs)
                rows[-1][field] = "OTHER"
                with self.assertRaisesRegex(ValueError, "WBS row 7"):
                    apply_tables(self.source, _csv_bytes(rows), self.boq)

    def test_wbs_malformed_rows_and_headers(self):
        rows = _csv_rows(self.wbs)
        for payload in (self.wbs + b'"unclosed', self.wbs + b"\r\n", self.wbs + b"before,\r\n",
                        self.wbs + b"\xff",
                        _csv_bytes(rows).replace(b"baseline_id,", b"calendar_id,", 1),
                        _csv_bytes(rows).replace(b"baseline_id,", b",", 1)):
            with self.subTest(payload=payload[-45:]):
                with self.assertRaisesRegex(ValueError, "WBS row"):
                    apply_tables(self.source, payload, self.boq)

    def test_wbs_rows_must_cover_both_stages(self):
        rows = [row for row in _csv_rows(self.wbs) if row["stage"] == "before"]
        with self.assertRaisesRegex(ValueError, "WBS after stage"):
            apply_tables(self.source, _csv_bytes(rows), self.boq)

    def test_wbs_strict_activity_date_link_and_duration(self):
        for field, value in (("activity_id", "=C"), ("wbs_id", " 002"), ("status", "unknown"),
                             ("baseline_start", "2026-5-04"), ("actual_finish", "2026-02-29"),
                             ("baseline_finish", ""), ("remaining_days", "1.0"),
                             ("predecessor_id", "UNKNOWN"), ("relation", "SS"), ("lag_days", "366"),
                             ("lag_days", ""), ("predecessor_id", "")):
            with self.subTest(field=field, value=value):
                rows = _csv_rows(self.wbs)
                rows[-1][field] = value
                with self.assertRaisesRegex(ValueError, "WBS"):
                    apply_tables(self.source, _csv_bytes(rows), self.boq)

    def test_wbs_duplicate_key_or_conflicting_definition(self):
        for index in (0, 1):
            rows = _csv_rows(self.wbs)
            with self.assertRaisesRegex(ValueError, "Repeated activity root or predecessor"):
                apply_tables(self.source, _csv_bytes(rows + [rows[index]]), self.boq)
        with self.assertRaisesRegex(ValueError, "Conflicting definitions"):
            apply_tables(self.source, _csv_bytes(rows + [dict(rows[-1], predecessor_id="F",
                                                             remaining_days="4")]), self.boq)


@unittest.skipUnless(HAS_XLSX, "openpyxl and defusedxml are required")
class LinkBoqTests(unittest.TestCase):
    def setUp(self):
        self.source = _sources()
        self.wbs = (ROOT / "wbs.csv").read_bytes()
        self.boq = (ROOT / "boq.xlsx").read_bytes()

    def _edit(self, field, value, row=2):
        return _edit_sheet(self.boq, lambda sheet: sheet.cell(row, BOQ_COLUMNS.index(field) + 1, value))

    def test_build_and_read_committed_samples_repeatably(self):
        # ZIP and workbook XML can differ between installed writers. Both must
        # yield the exact input data, and a second build here must be identical.
        regenerated = build_tables(self.source)
        self.assertEqual(regenerated[0], self.wbs)
        self.assertEqual(apply_tables(self.source, *regenerated), self.source)
        self.assertEqual(regenerated, build_tables(self.source))
        self.assertEqual(apply_tables(self.source, self.wbs, self.boq), self.source)

    def test_replace_only_table_arrays_from_either_column_order(self):
        originals = deepcopy(self.source)
        for stage in ("before", "after"):
            del self.source["schedule"][stage]["activities"]
            self.source["boq"][stage]["items"] = [{"bad_old_item": "do not use"}]
        unmodified_input = deepcopy(self.source)
        wbs = _csv_bytes(_csv_rows(self.wbs), WBS_COLUMNS[::-1])
        result = apply_tables(self.source, wbs, self.boq)
        self.assertEqual(result, originals)
        self.assertEqual(self.source, unmodified_input)
        self.assertIsNot(result["model"]["before"], self.source["model"]["before"])
        self.assertIsNot(result["schedule"]["before"]["calendar"], self.source["schedule"]["before"]["calendar"])
        self.assertIsNot(result["boq"]["before"]["qs_report"], self.source["boq"]["before"]["qs_report"])

    def test_multiple_fs_predecessors_and_leading_zeroes(self):
        activities = self.source["schedule"]["after"]["activities"]
        activities[0]["activity_id"] = "001"
        activities[1]["predecessors"][0]["activity_id"] = "001"
        activities[2]["predecessors"].append(dict(activity_id="001", relation="FS", lag_days=2))
        wbs, boq = build_tables(self.source)
        result = apply_tables(self.source, wbs, boq)
        self.assertEqual(result["schedule"]["after"]["activities"], activities)
        self.assertEqual(result["boq"]["before"]["items"][0]["item_code"], "001")

    def test_boq_price_and_source_bindings(self):
        for field in BOQ_COLUMNS[1:12]:
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, f"{field} does not match"):
                    apply_tables(self.source, self.wbs, self._edit(field, "OTHER", row=7))

    def test_boq_accepts_blank_price_whole_price_and_midnight_date(self):
        def edit(sheet):
            sheet["O2"] = None
            sheet["O3"] = 180000
            sheet["I2"] = datetime(2026, 4, 1)

        result = apply_tables(self.source, self.wbs, _edit_sheet(self.boq, edit))
        self.assertIsNone(result["boq"]["before"]["items"][0]["unit_price_vnd"])
        self.assertEqual(result["boq"]["before"]["items"][1]["unit_price_vnd"], "180000")
        self.assertEqual(self.source["boq"]["before"]["items"][0]["unit_price_vnd"], "1250000")

    def test_boq_rejects_numeric_ids_dates_units_and_prices(self):
        for field, value in (("item_code", 1), ("item_code", "@001"), ("item_code", " 001"),
                             ("unit", "m³"), ("unit_price_vnd", "12.2"), ("unit_price_vnd", "0"),
                             ("unit_price_vnd", "9999999999999999"),
                             ("price_date", datetime(2026, 4, 1, 12)), ("price_date", "20260401")):
            with self.subTest(field=field, value=value):
                with self.assertRaisesRegex(ValueError, "BOQ row 2"):
                    apply_tables(self.source, self.wbs, self._edit(field, value))

    def test_boq_rejects_duplicate_missing_and_extra_rows(self):
        def repeated(sheet):
            sheet.append([cell.value for cell in sheet[2]])

        mutations = (
            (repeated, "Duplicate item code"),
            (lambda sheet: sheet.delete_rows(5, 3), "BOQ after stage"),
            (lambda sheet: sheet.cell(8, 1, "after"), "BOQ row 8"),
            (lambda sheet: sheet.cell(2, 16, "extra"), "excess cell coordinate"),
            (lambda sheet: sheet.cell(1, 13, "region"), "Unexpected or repeated columns"),
        )
        for edit, message in mutations:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    apply_tables(self.source, self.wbs, _edit_sheet(self.boq, edit))

    def test_boq_rejects_hidden_formula_and_extra_sheet(self):
        mutations = {
            "hidden row": lambda sheet: setattr(sheet.row_dimensions[2], "hidden", True),
            "hidden column": lambda sheet: setattr(sheet.column_dimensions["O"], "hidden", True),
            "hidden default rows": lambda sheet: setattr(sheet.sheet_format, "zeroHeight", True),
            "trailing formula": lambda sheet: sheet.cell(8, 15, "=1+2"),
            "extra sheet": lambda sheet: sheet.parent.create_sheet("extra"),
        }
        for kind, edit in mutations.items():
            with self.subTest(kind=kind):
                with self.assertRaisesRegex(ValueError, "BOQ row"):
                    apply_tables(self.source, self.wbs, _edit_sheet(self.boq, edit))

    def test_boq_rejects_duplicate_xml_row_and_cell_coordinates(self):
        namespace = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
        part = "xl/worksheets/sheet1.xml"
        for duplicate_row in (True, False):
            buf = BytesIO()
            with ZipFile(BytesIO(self.boq)) as source, ZipFile(buf, "w") as target:
                for name in source.namelist():
                    content = source.read(name)
                    if name == part:
                        root = ElementTree.fromstring(content)
                        sheet = root.find(namespace + "sheetData")
                        if duplicate_row:
                            sheet.append(deepcopy(sheet[-1]))
                        else:
                            sheet[-1].append(deepcopy(sheet[-1][-1]))
                        content = ElementTree.tostring(root)
                    target.writestr(name, content)
            with self.assertRaisesRegex(ValueError, "Nonconsecutive worksheet row|Duplicate.*coordinate"):
                apply_tables(self.source, self.wbs, buf.getvalue())

    def test_bad_workbook_leaves_source_untouched(self):
        original = deepcopy(self.source)
        with self.assertRaisesRegex(ValueError, "BOQ row 1"):
            apply_tables(self.source, self.wbs, b"not an xlsx package")
        self.assertEqual(self.source, original)


if __name__ == "__main__":
    unittest.main()
