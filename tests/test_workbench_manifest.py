"""Manifest import, evidence and independent Hub replays, using fictional sources only."""

from contextlib import redirect_stdout
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from examples.workbench import manifest_demo as demo, trial
from servers import workbench_input as adapter, workbench_manifest as bulk
from servers.storage import encode

try:
    import openpyxl
    import defusedxml
except ImportError:
    openpyxl = None


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


class Manifest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.root = self.tmp / "job"
        self.args = demo.build(self.root, "json")
        self.config = read(self.args["manifest"])
        self.output = self.root / "A.json"

    def table(self, index=2):
        return self.config["tables"][index]

    def rewrite(self, operation, index=2):
        source = self.table(index)["source"]
        path = self.root / source["name"]
        rows = read(path)
        operation(rows)
        path.write_bytes(encode(rows))
        source["sha256"] = digest(path.read_bytes())

    def run_input(self, write=True):
        self.args["manifest"].write_bytes(encode(self.config))
        return adapter.run(**self.args, output=self.output if write else None)

    def rejected(self, error):
        result = self.run_input()
        self.assertFalse(result["valid"])
        self.assertIn(error, [e["error"] for e in result["errors"]])
        self.assertFalse(self.output.exists())
        self.assertIsNone(result["written"])

    def revise(self):
        status = self.run_input()
        self.assertTrue(status["valid"], status)
        self.args = demo.revise(self.root, self.root / "A.json.sources.json")
        self.output = self.root / "B.json"
        self.config = read(self.args["manifest"])

    def test_cli_preview_is_read_only_and_silent_about_data_values(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        out = StringIO()
        with patch("servers.runtime.run", side_effect=AssertionError("Unexpected dispatch")), redirect_stdout(out):
            code = adapter.main(["--packet", str(self.args["packet"]), "--manifest", str(self.args["manifest"])])
        self.assertEqual(code, 0)
        result = json.loads(out.getvalue())
        self.assertEqual(result["summary"]["rows"], 16)
        self.assertEqual(result["summary"]["initial"], 16)
        self.assertNotIn("T24", out.getvalue())
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.assertFalse(adapter.run(**self.args, source=self.output)["valid"])

    def test_ambiguous_quantity_has_row_and_hint_before_conversion(self):
        self.rewrite(lambda rows: rows[0].update(Gross="30.000"))
        preview = self.run_input()
        self.assertFalse(preview["valid"])
        issue, = preview["errors"]
        self.assertEqual((issue["error"], issue["row"], issue["column"]),
                         ("AMBIGUOUS_DECIMAL_SEPARATOR", 1, "Gross"))
        self.assertIn("dấu thập phân", issue["hint"])
        self.assertFalse(self.output.exists())

    def test_number_format_applies_only_to_the_declared_table_and_is_recorded(self):
        self.table()["number_format"] = dict(decimal=",", thousands=".")
        self.rewrite(lambda rows: rows[0].update(Gross="120.000.000", Rework="12,5"))
        result = self.run_input()
        self.assertTrue(result["valid"], result)
        proof = read(self.root / "A.json.sources.json")
        self.assertEqual(proof["manifest"]["tables"][2]["number_format"], self.table()["number_format"])
        row = next(r for r in proof["records"] if r["table"] == self.table()["name"])
        self.assertEqual(row["original"]["Gross"], "120.000.000")
        self.assertEqual(str(row["mapped"]["Gross"]), "120")
        self.assertEqual(row["mapped"]["Rework"], 0.0000125)

    def replay(self, fmt):
        folder = self.tmp / fmt
        args = demo.build(folder, fmt)
        original = args["packet"].read_bytes()
        output = []
        for revision, actual in (("A", 600), ("B", 620)):
            if revision == "B":
                args = demo.revise(folder, folder / "A.json.sources.json")
            target = folder / (revision + ".json")
            imported = bulk.run(**args, output=target)
            self.assertTrue(imported["valid"], imported)
            receipt = read(folder / imported["written"]["evidence"])
            self.assertEqual(receipt["packet_sha256"], digest(target.read_bytes()))
            self.assertEqual(receipt["manifest_sha256"], digest(args["manifest"].read_bytes()))
            self.assertEqual(read(folder / imported["written"]["summary"]), imported["summary"])
            line, = [r for r in receipt["records"] if r["key"] == ["T24"]]
            self.assertEqual((line["mapped"]["TaskUID"], line["mapped"]["Unit"]), ("001", "m²"))
            self.assertEqual(line["original"]["Unit"], "mm²")
            self.assertEqual(int(line["original"]["Gross"]), 120000000 if revision == "A" else 145000000)
            if fmt == "xlsx":
                self.assertEqual((line["sheet"], line["cells"]["TaskUID"], line["cells"]["Gross"]),
                                 ("Progress", "A6", "J6"))
            else:
                self.assertEqual(line["source_row"], 6 if fmt == "csv" else 5)
            self.assertEqual(line["sha256"], digest((folder / line["source"]).read_bytes()))
            with (folder / imported["written"]["csv"]).open(encoding="utf-8-sig", newline="") as stream:
                exported = list(csv.DictReader(stream))
            self.assertEqual(len(exported), 16)
            if revision == "B":
                self.assertEqual({r["rule"]: r["subject"] for r in receipt["changes"]},
                                 {"changed": "Progress / T24", "dependent": "Accepted / BB24"})
                summary = imported["summary"]
                self.assertEqual((summary["recheck"], summary["unchanged"]), (2, 14))
                self.assertEqual(receipt["history"][0]["revision"], "A")
                self.assertEqual(next(r for r in receipt["changes"] if r["rule"] == "dependent")["cause"]["key"], ["T24"])
                change = next(r for r in receipt["changes"] if r["rule"] == "changed")
                self.assertEqual(set(change["changed_fields"]), {"Gross", "Revision", "Rework"})
                self.assertEqual(change["previous"]["Gross"], 120)
                self.assertEqual(change["mapped"]["Gross"], 145)
            if openpyxl:
                with (folder / imported["written"]["xlsx"]).open("rb") as stream:
                    book = openpyxl.load_workbook(stream, read_only=True)
                    try:
                        self.assertEqual(book.sheetnames, ["Tổng hợp", "Đối chiếu", "Nguồn"])
                    finally:
                        book.close()
            doc, _, _ = trial.run_packet(read(target))
            summary = doc["summary"]
            self.assertEqual([summary[k] for k in ("planned", "actual", "accepted", "pending", "remaining")],
                             [650, actual, 540, actual - 540, 1000 - actual])
            output.append((target.read_bytes(), doc["summary"]))
        self.assertEqual(args["packet"].read_bytes(), original)
        return output

    def test_real_hub_csv_json_and_multiple_excel_sheets_have_identical_results(self):
        expected = self.replay("csv")
        self.assertEqual(expected, self.replay("json"))
        if openpyxl:
            self.assertEqual(expected, self.replay("xlsx"))

    def test_removed_and_added_keys_and_deleted_parents_only_mark_dependents(self):
        self.revise()
        def replace(rows):
            rows.pop(0)
            rows.append(dict(rows[0], Ticket="T-new", Gross=1000000))
        self.rewrite(replace)
        result = self.run_input()
        self.assertTrue(result["valid"])
        diff = read(self.root / "B.json.sources.json")["changes"]
        self.assertEqual({r["subject"]: r["rule"] for r in diff},
                         {"Progress / T20": "removed", "Progress / T-new": "added", "Progress / T24": "changed",
                          "Accepted / BB20": "dependent", "Accepted / BB21": "dependent", "Accepted / BB24": "dependent"})

    def test_transitive_dependencies_and_reordered_independent_rows(self):
        self.revise()
        self.table(1)["source"]["revision"] = "B"
        self.rewrite(lambda rows: rows[0].update(Planned=131000000), 1)
        self.rewrite(lambda rows: rows.reverse(), 3)
        result = self.run_input()
        self.assertTrue(result["valid"], result)
        self.assertEqual((result["summary"]["changed"], result["summary"]["dependent"]), (2, 3))
        self.assertEqual([r["subject"] for r in read(self.root / "B.json.sources.json")["changes"]
                          if r["rule"] == "dependent" and r["table"] == "Progress"], ["Progress / T20"])

    def test_prior_receipt_and_packet_must_still_match(self):
        self.revise()
        path = self.root / "A.json.sources.json"
        saved = path.read_bytes()
        path.write_bytes(saved + b"\n")
        self.rejected("PREVIOUS_CHANGED")
        path.write_bytes(saved)
        packet = self.root / "A.json"
        packet.write_bytes(packet.read_bytes() + b" ")
        self.rejected("PREVIOUS_PACKET_CHANGED")

    def test_no_revision_reuse_or_unexplained_replacement(self):
        self.revise()
        self.config["revision"] = "A"
        self.rejected("REVISION_REUSED_OR_HISTORY_LIMIT")
        self.config.update(revision="B", reason="")
        self.rejected("INVALID_MANIFEST_SCOPE")
        self.config["reason"] = "Check T24"
        self.table()["source"]["revision"] = "A"
        self.rejected("CHANGED_TABLE_REQUIRES_NEW_REVISION")

    def test_format_change_alone_requires_a_new_source_revision(self):
        self.revise()
        self.table(0)["number_format"] = dict(decimal=".", thousands=None)
        self.table(0)["source"]["revision"] = "A"
        self.rejected("CHANGED_TABLE_REQUIRES_NEW_REVISION")

    def test_rejects_missing_required_table_rebinding_and_repeated_targets(self):
        self.config["required"].append("Missing")
        self.rejected("REQUIRED_TABLES_MISSING")
        self.config["required"].pop()
        self.config["tables"].append(dict(self.table(), name="Duplicate"))
        self.rejected("OVERLAPPING_TARGETS")
        self.config["tables"].pop()
        self.config["tables"].pop()
        self.config["required"].pop()
        self.rejected("UNMAPPED_PACKET_TABLE")

    def test_wrong_scope_or_period_and_modified_template(self):
        for field, other in (("project", "Wrong"), ("as_of", "2026-07-25"), ("period_start", "2026-07-21")):
            old = self.config[field]
            self.config[field] = other
            self.rejected("PACKET_SCOPE_MISMATCH")
            self.config[field] = old
        self.config["template_sha256"] = "0" * 64
        self.rejected("TEMPLATE_CHANGED")

    def test_bad_cells_are_localized_without_creating_outputs(self):
        def corrupt(rows):
            rows[0]["TaskUID"] = 1
            rows[1]["Day"] = "2026-07-25"
            rows[2]["Unit"] = "m²"
            rows[3]["Ticket"] = "=SUM(1,1)"
        self.rewrite(corrupt)
        result = self.run_input()
        self.assertEqual(result["invalid_rows"], 4)
        self.assertEqual([(e["row"], e["error"]) for e in result["errors"]],
                         [(1, "EXPECTED_TEXT_CELL"), (2, "DAY_OUTSIDE_PERIOD"), (3, "SOURCE_UNIT_MISMATCH"),
                          (4, "FORMULA_LIKE_CELL")])
        self.assertFalse(any(p.name.startswith("A.json") for p in self.root.iterdir()))
        self.assertNotIn("SUM(", str(result))

    def test_rejects_changed_sources_unauthorized_inputs_and_duplicate_keys(self):
        ref = self.table()["source"]
        ref["authorized"] = False
        self.rejected("SOURCE_NOT_AUTHORIZED")
        ref["authorized"] = True
        ref["sha256"] = "0" * 64
        self.rejected("SOURCE_CHANGED")
        self.rewrite(lambda rows: rows.append(dict(rows[1])))
        self.rejected("DUPLICATE_ROW_KEY")

    def test_rejects_unsafe_names_and_never_overwrites(self):
        ref = self.table()["source"]
        old = ref["name"]
        for name in ("../source.csv", r"..\other.json", "/data.json", "file.json:stream"):
            ref["name"] = name
            self.rejected("EXPECTED_LOCAL_FILENAME")
        ref["name"] = old
        outside = self.tmp / "outside.json"
        status = bulk.run(**self.args, output=outside)
        self.assertFalse(status["valid"])
        self.assertFalse(outside.exists())
        existing = self.root / "A.json.review.csv"
        existing.write_bytes(b"preserve")
        self.rejected("OUTPUT_ALREADY_EXISTS")
        self.assertEqual(existing.read_bytes(), b"preserve")
        self.assertFalse((self.root / "A.json.sources.json").exists())

    def test_partial_publication_is_cleaned_up(self):
        original = Path.open
        def interrupted(path, mode="r", *args, **kwargs):
            if path.name == "A.json" and mode == "xb":
                raise OSError("PRIVATE_PATH")
            return original(path, mode, *args, **kwargs)
        with patch.object(Path, "open", interrupted):
            result = self.run_input()
        self.assertFalse(result["valid"])
        self.assertNotIn("PRIVATE_PATH", str(result))
        self.assertFalse(any(p.name.startswith("A.json") for p in self.root.iterdir()))

    def test_excel_is_optional_for_csv_and_json(self):
        with patch.dict(sys.modules, {"openpyxl": None}):
            result = self.run_input()
            self.assertTrue(result["valid"])
            self.assertNotIn("xlsx", result["written"])
            self.assertTrue((self.root / "A.json.review.csv").is_file())

    def test_missing_table_reports_the_table_name_and_no_local_path(self):
        (self.root / self.table()["source"]["name"]).unlink()
        result = self.run_input()
        self.assertEqual(result["errors"], [dict(error="LOCAL_FILE_REQUIRED", tables=["Progress"])])
        self.assertNotIn(str(self.root), str(result))

    def test_input_keys_and_dependency_names_are_checked_before_loading(self):
        self.table()["columns"][0]["type"] = "date"
        self.rejected("EXPECTED_TEXT_KEYS")
        self.table()["columns"][0]["type"] = "text"
        self.table()["depends_on"][0]["on"].append("NotInParent")
        self.rejected("UNKNOWN_JOIN_FIELD")

    def test_manifest_row_limit_stops_without_output(self):
        with patch.object(bulk, "MAX_ROWS", 5):
            self.rejected("SPLIT_MANIFEST")

    @unittest.skipUnless(openpyxl, "Excel reader not available")
    def test_workbook_rejects_formulas_hidden_sheets_external_links_and_macros(self):
        folder = self.tmp / "xlsx"
        self.args = demo.build(folder, "xlsx")
        self.output = folder / "out.json"
        self.config = read(self.args["manifest"])
        path = folder / self.table()["source"]["name"]
        raw = path.read_bytes()
        for mode, code in (("formula", "UNSAFE_WORKBOOK"), ("hidden", "HIDDEN_WORKSHEET"),
                           ("macro", "UNSAFE_XLSX_PART"), ("external", "UNSAFE_WORKBOOK")):
            with self.subTest(mode=mode):
                result = BytesIO()
                with ZipFile(BytesIO(raw)) as original, ZipFile(result, "w") as modified:
                    for name in original.namelist():
                        data = original.read(name)
                        if mode == "formula" and name == "xl/worksheets/sheet4.xml":
                            data = data.replace(b"<v>", b"<f>1+2</f><v>", 1)
                        if mode == "hidden" and name == "xl/workbook.xml":
                            data = data.replace(b'state="visible"', b'state="hidden"', 1)
                        if mode == "external" and name == "_rels/.rels":
                            data = data.replace(b"<Relationship ", b'<Relationship TargetMode="External" ', 1)
                        modified.writestr(name, data)
                    if mode == "macro":
                        modified.writestr("xl/vbaProject.bin", b"synthetic")
                path.write_bytes(result.getvalue())
                for t in self.config["tables"]:
                    t["source"]["sha256"] = digest(path.read_bytes())
                self.rejected(code)

    @unittest.skipUnless(openpyxl, "Excel reader not available")
    def test_sheet_and_sheet_identity_must_match_even_with_same_file(self):
        self.args = demo.build(self.tmp / "book", "xlsx")
        self.config = read(self.args["manifest"])
        self.output = self.args["manifest"].parent / "A.json"
        self.table()["source"]["sheet"] = "Absent"
        self.rejected("WORKSHEET_MISMATCH")
        self.table()["source"]["sheet"] = "Accepted"
        self.rejected("REPEATED_SOURCE_TABLE")


if __name__ == "__main__":
    unittest.main()
