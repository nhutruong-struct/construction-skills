"""Regression cases for sheet dependencies, BCF identity and measured PDF proofs."""

from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import print_coordination as sample
from servers.print_coordination import review
from servers.storage import encode, valid_id


HEADER = dict(scope="B", as_of="2026-07-31", project="DEMO", revision="A", mode="sample")


def _line(doc, key):
    row, = (row for row in doc["rows"] if row["subject"] == key)
    return row


class PrintCoordination(unittest.TestCase):
    def exercise(self, code, tables):
        original = deepcopy(tables)
        doc = review(code, HEADER, tables)
        self.assertEqual(tables, original)
        encode(doc)
        known = {table: {row["id"] for row in records} for table, records in tables.items()}
        keys = set()
        for row in doc["rows"]:
            valid_id(row["rule"])
            self.assertTrue(row["recipient"])
            self.assertTrue(row["links"])
            self.assertNotIn((row["subject"], row["rule"]), keys)
            keys.add((row["subject"], row["rule"]))
            for table, key in row["links"]:
                self.assertIn(key, known[table])
        return doc

    def test_nine_acceptance_cases(self):
        for code, scenario in sample.cases().items():
            for phase in ("base", "invalid", "revised"):
                with self.subTest(code=code, phase=phase):
                    tables, expected = scenario[phase]
                    doc = self.exercise(code, tables)
                    for path, value in expected.items():
                        actual = doc
                        for key in path.split("."):
                            actual = actual[int(key)] if isinstance(actual, list) else actual[key]
                        self.assertEqual(actual, value, path)
                    target = _line(doc, scenario["key"])
                    self.assertEqual(target["outcome"], "unknown" if phase == "invalid" else "pass")

    def test_r29_two_distinct_sheet_problems_keep_eight_independent(self):
        tables = sample._sheet_register()["invalid"][0]
        next(row for row in tables["sheets"] if row["id"] == "NEW-S-02")["views"] = []
        doc = self.exercise("R29", tables)
        self.assertEqual(doc["summary"], dict(sheets=10, changed_sheets=2, unchanged_sheets=8, held_sheets=2))
        first, second = (_line(doc, key) for key in ("S-01", "S-02"))
        self.assertEqual(first["pdf_filename"], "S-01A-R02.pdf")
        self.assertEqual(second["missing_views"], ["V-02"])
        self.assertEqual(_line(doc, "S-03")["level"], "L2")

    def test_r29_unauthorized_revision_tampering_or_outside_change_stays_local(self):
        tables = sample._sheet_register()["base"][0]
        next(row for row in tables["objects"] if row["id"] == "OBS-after-2")["size_mm"] = 260
        doc = self.exercise("R29", tables)
        self.assertEqual(_line(doc, "S-03")["outcome"], "unknown")
        self.assertEqual(_line(doc, "S-01")["affected_equipment"], ["EQ-01"])
        self.assertEqual(_line(doc, "S-02")["outcome"], "pass")

    def test_r29_same_display_name_cannot_replace_the_stable_view_or_rename_permission(self):
        tables = sample._sheet_register()["base"][0]
        sheets = tables["sheets"]
        next(row for row in sheets if row["id"] == "NEW-S-02")["views"] = ["OTHER-SAME-NAME"]
        tables["renames"][0]["confirmed"] = False
        doc = self.exercise("R29", tables)
        self.assertEqual(_line(doc, "S-02")["missing_views"], ["V-02"])
        self.assertEqual(_line(doc, "S-01")["outcome"], "unknown")
        self.assertEqual(_line(doc, "S-03")["outcome"], "pass")

    def test_r30_requires_verified_receipt_with_this_old_and_new_run(self):
        for patch in (dict(run="W29"), dict(receipt_id="OTHER")):
            with self.subTest(patch=patch):
                tables = sample._topics()["base"][0]
                tables["previous"][0].update(patch)
                doc = self.exercise("R30", tables)
                self.assertEqual(_line(doc, "BCF-01")["outcome"], "unknown")
                self.assertEqual(_line(doc, "BCF-07")["outcome"], "pass")
        tables = sample._topics()["base"][0]
        tables["receipts"][0]["sha256"] = "0"*64
        doc = self.exercise("R30", tables)
        self.assertEqual(doc["summary"]["linked_topics"], 0)
        self.assertFalse(doc["data"]["closed"])

    def test_r30_changed_preflight_scope_cannot_be_cured_by_a_new_digest(self):
        tables = sample._topics()["base"][0]
        receipt = tables["receipts"][0]
        pair = next(r for r in receipt["result"]["rows"] if r["rule"] == "federation_pair" and r["subject"] == "T-01")
        pair["zone"] = "L8"
        receipt["sha256"] = sha256(encode(receipt["result"])).hexdigest()
        doc = self.exercise("R30", tables)
        self.assertEqual(doc["summary"]["linked_topics"], 1)
        self.assertEqual(_line(doc, "BCF-07")["outcome"], "pass")

    def test_r30_wrong_alias_revision_and_out_of_range_location_do_not_guess(self):
        tables = sample._topics()["base"][0]
        next(row for row in tables["aliases"] if row["id"] == "MAP-05")["after_revision"] = "R04"
        tables["current"][0]["xyz"][0] += 6
        doc = self.exercise("R30", tables)
        self.assertEqual(_line(doc, "BCF-01")["outcome"], "unknown")
        self.assertEqual(_line(doc, "BCF-05")["outcome"], "unknown")
        self.assertEqual(_line(doc, "BCF-08")["state"], "split")
        self.assertEqual(_line(doc, "BCF-07")["outcome"], "pass")

    def test_r36_changed_bytes_or_measurement_checksum_propagates_only_to_dependent_sheet(self):
        for table, attr, value in (("pdfs", "content_b64", "JVBERi0xLjQKJSVFT0Y="),
                                   ("measurements", "pdf_sha256", "0"*64),
                                   ("measurements", "method", "raster")):
            with self.subTest(table=table, attr=attr):
                tables = sample._prints()["base"][0]
                tables[table][0][attr] = value
                doc = self.exercise("R36", tables)
                self.assertEqual([r["outcome"] for r in doc["rows"]], ["unknown", "unknown", "pass"])
                self.assertEqual(_line(doc, "S-02")["holding_sheets"], ["S-01"])

    def test_r36_held_or_wrong_revision_in_shopdrawing_receipt_blocks_print(self):
        for change in (dict(revision="R02"), dict(state="hold")):
            tables = sample._prints()["base"][0]
            receipt = tables["receipts"][0]
            sheet = next(row for row in receipt["result"]["rows"]
                         if row["rule"] == "SHOP_SHEET_STATUS" and row["sheet_id"] == "S-01")
            sheet.update(change)
            receipt["sha256"] = sha256(encode(receipt["result"])).hexdigest()
            doc = self.exercise("R36", tables)
            self.assertEqual(_line(doc, "S-01")["outcome"], "unknown")
            self.assertEqual(_line(doc, "S-03")["outcome"], "pass")

    def test_r36_view_tolerance_and_layout_are_independent_checks(self):
        tables = sample._prints()["base"][0]
        tables["pdfs"][0]["height_mm"] = 300
        doc = self.exercise("R36", tables)
        self.assertEqual(_line(doc, "S-01")["outcome"], "unknown")
        tables = sample._prints()["base"][0]
        tables["measurements"][0]["measured_mm"] = 59.5
        doc = self.exercise("R36", tables)
        self.assertEqual(_line(doc, "S-01")["checks"][0]["delta_mm"], -0.5)
        self.assertEqual(_line(doc, "S-01")["outcome"], "pass")
        tables["measurements"][0]["measured_mm"] = 59.499
        doc = self.exercise("R36", tables)
        self.assertEqual(_line(doc, "S-01")["outcome"], "unknown")

    def test_r36_no_scale_converts_no_length(self):
        tables = sample._prints()["base"][0]
        tables["views"][2].update(scale=None, reference_id=None, model_length_mm=None, tolerance_mm=None)
        tables["measurements"].pop()
        row = _line(self.exercise("R36", tables), "S-03")
        self.assertEqual((row["outcome"], row["checks"][0]["state"], row["checks"][0]["expected_mm"]),
                         ("pass", "nts", None))

    def test_bad_tables_and_duplicate_storage_ids_are_rejected(self):
        tables = sample._sheet_register()["base"][0]
        clone = deepcopy(tables)
        del clone["relations"]
        with self.assertRaisesRegex(ValueError, "PRINT_COORDINATION_INPUT"):
            review("R29", HEADER, clone)
        tables["sheets"].append(dict(tables["sheets"][0]))
        with self.assertRaisesRegex(ValueError, "PRINT_COORDINATION_DUPLICATE_ID"):
            review("R29", HEADER, tables)


if __name__ == "__main__":
    unittest.main()
