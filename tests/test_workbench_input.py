"""Bounded input preparation and a separate, explicit replay of the fictional progress packet."""
from contextlib import redirect_stdout
import csv
from datetime import date, datetime
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from examples.workbench import pc, trial
from servers import workbench_input as adapter
from servers.storage import encode


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "workbench"


class WorkbenchInput(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.packet = self.root / "packet.json"
        self.mapping = self.root / "map.json"
        self.source = self.root / "shift-rows.csv"
        self.output = self.root / "new.json"
        self.sidecar = self.root / "new.json.sources.json"
        self.config = json.loads((EXAMPLES / "column-map.json").read_bytes())
        self.source.write_bytes((EXAMPLES / self.source.name).read_bytes())
        self.original = self.source.read_text(encoding="utf-8-sig")
        self.rows = list(csv.DictReader(StringIO(self.original)))
        self.tool = "progress_quantity_track"
        self.template = trial.packet(self.tool, pc.cases()[self.tool])
        self.packet.write_bytes(encode(self.template))

    def run_input(self, write=False):
        self.mapping.write_bytes(encode(self.config))
        return adapter.run(self.packet, self.mapping, self.source, self.output if write else None)

    def change_format(self, suffix):
        self.source = self.source.with_suffix(suffix)
        self.config["source"]["name"] = self.source.name

    def rejected(self, text):
        response = self.run_input(write=True)
        self.assertFalse(response["valid"])
        self.assertIn(text, str(response["errors"]))
        self.assertFalse(self.output.exists())
        self.assertFalse(self.sidecar.exists())
        return response

    def test_cli_preview_never_dispatches_or_writes(self):
        out = StringIO()
        self.mapping.write_bytes(encode(self.config))
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with patch("servers.runtime.run", side_effect=AssertionError), redirect_stdout(out):
            code = adapter.main(["--packet", str(self.packet), "--map", str(self.mapping), "--source", str(self.source)])
        self.assertEqual(code, 0)
        result = json.loads(out.getvalue())
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["rows"], 5)
        self.assertEqual(result["first"]["mapped"]["TaskUID"], "001")
        self.assertEqual(result["first"]["source_row"], 2)
        self.assertEqual(result["first"]["mapped"]["Unit"], "m²")
        self.assertNotIn("T24", out.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_replay_new_packet_and_provenance(self):
        preview = self.run_input(write=True)
        self.assertTrue(preview["valid"], preview["errors"])
        generated = json.loads(self.output.read_bytes())
        proof = json.loads(self.sidecar.read_bytes())
        self.assertEqual(proof["source_sha256"], sha256(self.source.read_bytes()).hexdigest())
        self.assertEqual(proof["map_sha256"], sha256(self.mapping.read_bytes()).hexdigest())
        self.assertEqual(proof["packet_sha256"], sha256(self.output.read_bytes()).hexdigest())
        self.assertEqual(proof["source_columns"], list(self.rows[0]))
        self.assertEqual(proof["rows"][-1], dict(source_row=6, target_index=4, values=self.rows[-1]))
        self.assertEqual(proof["config"]["path"], ["rows"])
        self.assertEqual(self.packet.read_bytes(), encode(self.template))
        self.assertEqual(self.source.read_text(encoding="utf-8-sig"), self.original)
        self.assertEqual(generated["args"], self.template["args"])
        for key, data in generated["assets"].items():
            if key != "pc-diary":
                self.assertEqual(data, self.template["assets"][key])
        # Only the test harness initiates business review, on this known fictional sample.
        doc, _, files = trial.run_packet(generated)
        self.assertIn("review.csv", files)
        self.assertEqual([doc["summary"][k] for k in ("planned", "actual", "accepted", "shortfall", "pending")],
                         [650, 620, 540, 30, 80])

    def test_existing_inputs_and_sidecars_are_protected(self):
        self.sidecar.write_bytes(b"prior evidence")
        self.assertFalse(self.run_input(True)["valid"])
        self.assertFalse(self.output.exists())
        self.assertEqual(self.sidecar.read_bytes(), b"prior evidence")
        self.output = self.packet
        self.assertFalse(self.run_input(True)["valid"])
        self.assertEqual(self.packet.read_bytes(), encode(self.template))

    def test_authorization_before_source_content(self):
        self.config["source"]["authorized"] = False
        self.source.write_bytes(b"\xff")
        self.rejected("SOURCE_NOT_AUTHORIZED")
        self.config["source"].update(authorized=True, sha256="0" * 64)
        self.rejected("SOURCE_CHANGED")
        self.config["source"]["name"] = "other.csv"
        self.rejected("SOURCE_NOT_AUTHORIZED")
        self.change_format(".xlsm")
        self.rejected("UNSUPPORTED_SOURCE_FORMAT")

    def test_wrong_asset_scope_path_or_tool(self):
        for key, value, error in (("asset", "other", "MISSING_OR_UNBOUND_ASSET"),
                                  ("project", "OTHER", "PACKET_SCOPE_MISMATCH"),
                                  ("as_of", "2026-07-25", "PACKET_SCOPE_MISMATCH"),
                                  ("tool", "work_route", "INVALID_PACKET"),
                                  ("path", ["scope"], "EXPECTED_OBJECT_ARRAY"),
                                  ("path", ["rows", -1], "INVALID_ARRAY_PATH"),
                                  ("path", ["nonexistent", "rows"], "ARRAY_PATH_NOT_FOUND")):
            with self.subTest(key=key):
                old, self.config[key] = self.config[key], value
                self.rejected(error)
                self.config[key] = old

    def test_numeric_ids_cannot_silently_lose_leading_zeroes(self):
        self.config["columns"][0]["type"] = "integer"
        self.config["units"].append({"column": None, "fields": ["TaskUID"], "rule": "identity",
                                     "from": "id", "to": "id"})
        self.rejected("EXPECTED_PLAIN_DECIMAL")

    def test_missing_workbook_reader_does_not_affect_json_or_csv(self):
        with patch.dict("sys.modules", {"openpyxl": None}):
            self.assertTrue(self.run_input()["valid"])
            self.change_format(".xlsx")
            self.config["source"]["sheet"] = "Ca 1"
            self.source.write_bytes(b"not a workbook")
            self.rejected("XLSX_READER_UNAVAILABLE")

    def test_nested_array_path_preserves_other_keys(self):
        diary = self.template["assets"]["pc-diary"]
        diary["tables"] = [{"rows": diary.pop("rows"), "unchanged": 13}]
        self.packet.write_bytes(encode(self.template))
        self.config["path"] = ["tables", 0, "rows"]
        self.assertTrue(self.run_input(True)["valid"])
        nested = json.loads(self.output.read_bytes())["assets"]["pc-diary"]["tables"][0]
        self.assertEqual(nested["unchanged"], 13)
        self.assertEqual(nested["rows"][-1]["Gross"], "145")

    def test_unknown_and_duplicate_columns(self):
        self.source.write_text(self.original.replace("Mã BOQ", "mã việc"), encoding="utf-8")
        self.rejected("DUPLICATE_COLUMN")
        self.source.write_text(self.original.replace("Mã BOQ", "Mã cũ"), encoding="utf-8")
        self.rejected("COLUMN_MISMATCH")
        self.config["columns"][1]["target"] = "TaskUID"
        self.rejected("DUPLICATE_COLUMN")
        self.config["columns"][1]["target"] = "Other"
        self.rejected("TARGET_COLUMN_MISMATCH")

    def test_invalid_rows_show_location_without_partial_write(self):
        self.source.write_text(self.original.replace("T21", "=1+2").replace("2026-07-24", "2026-02-29"),
                               encoding="utf-8")
        result = self.rejected("FORMULA_LIKE_CELL")
        self.assertEqual(result["first"]["mapped"]["Ticket"], "T20")
        self.assertEqual(result["invalid_rows"], 2)
        self.assertEqual(result["errors"][1]["error"], "INVALID_DATE")
        self.assertEqual(result["errors"][1]["row"], 6)

    def test_single_json_row_or_array_and_duplicate_keys(self):
        self.change_format(".json")
        for value, count in ((self.rows[0], 1), (self.rows, 5)):
            self.source.write_bytes(encode(value))
            preview = self.run_input()
            self.assertTrue(preview["valid"], preview["errors"])
            self.assertEqual(preview["rows"], count)
            self.assertEqual(preview["first"]["source_row"], 1)
            self.assertEqual(preview["first"]["mapped"]["TaskUID"], "001")
        self.source.write_bytes(b'{"id":1,"id":2}')
        self.rejected("Duplicate key")
        self.rows[0]["Mã việc"] = 1
        self.source.write_bytes(encode(self.rows))
        self.rejected("EXPECTED_TEXT_CELL")

    def test_declared_conversion_and_rounding(self):
        self.change_format(".json")
        self.rows[0].update({"Đơn vị": "cm²", "Tổ báo": "1200500"})
        self.source.write_bytes(encode(self.rows[0]))
        self.rejected("SOURCE_UNIT_MISMATCH")
        rule = self.config["units"][0]
        rule["from"] = "cm²"
        self.rejected("UNIT_CONVERSION_REQUIRED")
        rule["rule"] = "cm2_to_m2"
        preview = self.run_input()
        self.assertEqual(preview["first"]["mapped"]["Gross"], "120.05")
        self.assertEqual(preview["first"]["original"]["Đơn vị"], "cm²")
        self.assertEqual(preview["first"]["mapped"]["Unit"], "m²")
        self.config["columns"][-2]["type"] = "integer"
        self.rejected("FRACTIONAL_INTEGER")
        self.config["units"] = []
        self.rejected("MISSING_UNIT_RULE")

    def test_nulls_and_blank_numbers_are_not_zero(self):
        self.source.write_text(self.original.replace(",120,0", ",120,", 1), encoding="utf-8")
        self.rejected("REQUIRED_CELL")
        self.config["columns"][-1]["nullable"] = True
        preview = self.run_input()
        self.assertIsNone(preview["first"]["mapped"]["Rework"])
        self.source.write_text(self.original.replace(",120,0", ",120,NaN", 1), encoding="utf-8")
        self.rejected("EXPECTED_PLAIN_DECIMAL")

    def test_size_row_and_error_limits(self):
        with patch.object(adapter.tables, "MAX_BYTES", 16):
            self.rejected("EMPTY_OR_OVERSIZED_INPUT")
        with patch.object(adapter, "MAX_ROWS", 4):
            self.rejected("TOO_MANY_ROWS")
        with patch.object(adapter, "MAX_ERRORS", 2):
            self.source.write_text(self.original.replace("m²", "kg"), encoding="utf-8")
            result = self.rejected("SOURCE_UNIT_MISMATCH")
            self.assertEqual(len(result["errors"]), 2)
            self.assertEqual(result["invalid_rows"], 5)

    def test_three_decimal_places_are_accepted_only_for_typed_or_declared_values(self):
        try:
            from openpyxl import Workbook
            import defusedxml
        except ImportError:
            self.skipTest("Optional XLSX dependencies unavailable")
        vi = dict(decimal=",", thousands=".")
        self.change_format(".json")
        for value in (1.234, 12.125, 0.125, 1234.567, -0.0):
            self.source.write_text(json.dumps([self.rows[0] | {"Tổ báo": value}]), encoding="utf-8")
            self.assertEqual(self.run_input()["first"]["mapped"]["Gross"], str(value) if value else "0")
        self.change_format(".xlsx")
        wb = Workbook()
        self.addCleanup(wb.close)
        self.config["source"]["sheet"] = wb.active.title
        wb.active.append(list(self.rows[0]))
        wb.active.append(list(self.rows[0].values()))
        for value in (1.234, 12.125, 0.125, 1234.567):
            wb.active["J2"] = value
            wb.save(self.source)
            self.assertEqual(self.run_input()["first"]["mapped"]["Gross"], str(value))
        wb.active["J2"] = "1.500"
        wb.save(self.source)
        self.rejected("AMBIGUOUS_DECIMAL_SEPARATOR")
        self.config["number_format"] = dict(decimal=".", thousands=None)
        self.assertEqual(self.run_input()["first"]["mapped"]["Gross"], "1.5")
        self.config["number_format"] = vi
        self.assertEqual(self.run_input()["first"]["mapped"]["Gross"], "1500")
        wb.active["J2"] = 12.125
        wb.save(self.source)
        self.template["assets"]["pc-diary"]["number_format"] = vi
        self.packet.write_bytes(encode(self.template))
        self.assertTrue(self.run_input(write=True)["valid"])
        proof = json.loads(self.sidecar.read_bytes())
        self.assertEqual(proof["config"]["number_format"], vi)
        diary = json.loads(self.output.read_bytes())["assets"]["pc-diary"]
        self.assertEqual(diary["rows"][0]["Gross"], "12.125")
        self.assertEqual(diary["number_format"], dict(decimal=".", thousands=None))
        from servers.pc_sources import read_rows
        loaded = read_rows(diary, "Progress", diary["scope"], None, [])
        self.assertEqual(str(loaded[0]["Gross"]), "12.125")

    def test_bad_or_conflicting_separators_are_rejected(self):
        for spec in (None, {}, {"decimal": "."}, dict(decimal=".", thousands="."),
                     dict(decimal="", thousands="."), dict(decimal=".", thousands=" "),
                     dict(decimal=",", thousands=None, rounding=2)):
            self.config["number_format"] = spec
            self.rejected("INVALID_NUMBER_FORMAT")

    def test_xlsx_dates_sheet_and_formula(self):
        try:
            from openpyxl import Workbook
            import defusedxml
        except ImportError:
            self.skipTest("Optional XLSX dependencies unavailable")
        self.change_format(".xlsx")
        self.config["source"]["sheet"] = "Ca 1"
        book = Workbook()
        self.addCleanup(book.close)
        sheet = book.active
        sheet.title = "Ca 1"
        sheet.append(list(self.rows[0]))
        sheet.append(list(self.rows[0].values()))
        sheet["E2"] = date(2026, 7, 20)
        book.save(self.source)
        preview = self.run_input()
        self.assertTrue(preview["valid"], preview["errors"])
        self.assertEqual(preview["first"]["mapped"]["TaskUID"], "001")
        self.assertEqual(preview["first"]["mapped"]["Day"], "2026-07-20")
        self.config["source"]["sheet"] = "Ca 2"
        self.rejected("WORKSHEET_MISMATCH")
        self.config["source"]["sheet"] = "Ca 1"
        sheet["E2"] = datetime(2026, 7, 20, 8)
        book.save(self.source)
        self.rejected("DATE_CONTAINS_TIME")
        sheet["J2"] = "=10+110"
        book.save(self.source)
        self.rejected("formulas")
