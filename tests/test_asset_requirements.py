"""Independent denominators, applicability changes and versioned asset evidence."""

from copy import deepcopy
import unittest

from examples.workbench import asset_requirements as sample
from examples.workbench.proof import verify
from servers.asset_requirements import review
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", revision="A", as_of="2026-07-31", mode="sample")


class AssetRequirements(unittest.TestCase):
    def run_document(self, code, tables):
        original = deepcopy(tables)
        doc = review(code, HEADER, tables)
        self.assertEqual(tables, original)
        encode(doc)
        known = {table: {row["id"] for row in rows} for table, rows in tables.items()}
        for row in doc["rows"]:
            self.assertTrue(row["links"])
            self.assertTrue(row["recipient"])
            for table, key in row["links"]:
                self.assertIn(key, known[table])
        return doc

    def test_examples_show_exactly_one_affected_object_and_valid_repair(self):
        for code, case in sample.cases().items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(code=code, stage=stage):
                    tables, assertions = case[stage]
                    doc = self.run_document(code, tables)
                    verify(doc, assertions, code + stage)
                    held = [r["subject"] for r in doc["rows"] if r["outcome"] in {"unknown", "fail", "warning"}]
                    self.assertEqual(held, [case["key"]] if stage == "invalid" else [])

    def test_twelve_walls_derive_the_seven_object_denominator(self):
        doc = self.run_document("R34", sample.wall_scope())
        values = doc["summary"]
        self.assertEqual([values[x] for x in ("objects", "applies", "outside", "undetermined", "passed", "failed")],
                         [12, 7, 4, 1, 5, 2])
        self.assertAlmostEqual(values["rate_percent"], 100 * 5/7, places=6)
        self.assertEqual(values["previous_applies"], 6)
        self.assertEqual(doc["data"]["changed_scope"], ["W07"])
        by_asset = {row["subject"]: row for row in doc["rows"]}
        self.assertEqual(by_asset["W12"]["outcome"], "unknown")
        self.assertEqual(by_asset["W07"]["previous_applicability"], "outside")
        self.assertEqual(by_asset["W07"]["applicability"], "applies")

    def test_type_property_is_not_satisfied_at_the_instance_level(self):
        tables = sample.cases()["R34"]["base"][0]
        prop = tables["properties"][0]
        prop["instance"] = prop["type"]
        prop["type"] = {}
        doc = self.run_document("R34", tables)
        self.assertEqual(doc["rows"][0]["outcome"], "fail")
        self.assertEqual(doc["summary"]["applies"], 7)

    def test_rule_exception_requires_exact_revision_author_and_date(self):
        tables = sample.wall_scope()
        waiver = dict(id="WAIVER", object_id="W05", rule_id="FIRE", rule_revision="W02", field="fire_rating",
                      approved=True, approved_by="BIM Manager", issued_on="2026-07-21", expires_on="2026-07-31",
                      source="NOTE-AB#4")
        tables["exceptions"] = [waiver]
        doc = self.run_document("R34", tables)
        self.assertEqual(doc["rows"][4]["waived"], ["fire_rating"])
        self.assertEqual(doc["summary"]["passed"], 6)
        self.assertIn(["exceptions", "WAIVER"], doc["rows"][4]["links"])
        for patch in ({"rule_revision": "W01"}, {"expires_on": "2026-07-30"}, {"approved_by": None},
                      {"issued_on": "2026-08-01"}):
            with self.subTest(patch=patch):
                tables["exceptions"] = [dict(waiver, **patch)]
                doc = self.run_document("R34", tables)
                self.assertEqual(doc["rows"][4]["outcome"], "fail")

    def test_fifty_asset_chain_with_independent_fm_threshold(self):
        cases = sample.asset_change()
        by_phase = {}
        for stage, count, room, file_rev, missing in (("before", 47, "P101", "V02", ["EQ-48", "EQ-49", "EQ-50"]),
                                                     ("after", 48, "P201", "V03", ["EQ-49", "EQ-50"])):
            tables = cases[stage]
            proof = self.run_document("R34", tables["R34"])
            tables["R35"]["rule_evidence"] = proof["data"]["asset_evidence"]
            doc = self.run_document("R35", tables["R35"])
            self.assertEqual(doc["summary"]["register_assets"], 50)
            self.assertEqual(doc["summary"]["valid_assets"], count)
            self.assertEqual(doc["summary"]["coverage_percent"], 2 * count)
            self.assertIs(doc["summary"]["meets_threshold"], count == 48)
            self.assertEqual(doc["summary"]["duplicate_delivery_rows"], count-47)
            self.assertEqual(doc["data"]["missing_assets"], missing)
            eq01 = doc["data"]["assets"][0]
            self.assertEqual((eq01["asset_id"], eq01["serial"], eq01["level"], eq01["room"], eq01["package_id"],
                              eq01["package_revision"], eq01["file_revision"], eq01["delivery_id"]),
                             ("EQ-01", "SN01", "L1", room, "P01", "R2", file_rev, "DEL-EQ-01"))
            by_phase[stage] = doc["data"]["assets"][1]
        stable = ("asset_id", "serial", "level", "room")
        self.assertEqual(tuple(by_phase["before"][k] for k in stable), ("EQ-02", "SN02", "L2", "P102"))
        self.assertEqual(tuple(by_phase["before"][k] for k in stable), tuple(by_phase["after"][k] for k in stable))

    def test_old_rule_evidence_or_wrong_scope_cannot_follow_new_asset_location(self):
        cases = sample.asset_change()
        for patch in ({"room": "P101"}, {"rule_revision": "D02"}, {"scope": "A"}, {"project": "OTHER"}):
            with self.subTest(patch=patch):
                tables = deepcopy(cases["after"])
                proof = self.run_document("R34", tables["R34"])["data"]["asset_evidence"]
                proof[0].update(patch)
                tables["R35"]["rule_evidence"] = proof
                doc = self.run_document("R35", tables["R35"])
                self.assertEqual((doc["rows"][0]["outcome"], doc["rows"][1]["outcome"]), ("unknown", "pass"))
                self.assertEqual(doc["summary"]["coverage_percent"], 94)

    def test_rule_will_not_emit_asset_proof_for_different_serial(self):
        tables = sample.asset_change()["after"]["R34"]
        tables["properties"][0]["instance"]["serial"]["value"] = "SN02"
        doc = self.run_document("R34", tables)
        self.assertEqual(doc["rows"][0]["outcome"], "fail")
        self.assertEqual(doc["data"]["asset_evidence"][0]["asset_id"], "EQ-02")

    def test_no_percent_without_independent_or_unambiguous_register(self):
        for mode in ("empty", "ineligible", "duplicate", "serial"):
            with self.subTest(mode=mode):
                tables = sample.cases()["R35"]["base"][0]
                if mode == "empty":
                    tables["register"] = []
                elif mode == "ineligible":
                    tables["register"][0]["independent"] = False
                elif mode == "duplicate":
                    tables["register"].append(dict(tables["register"][0], id="COPY"))
                else:
                    tables["register"][0]["serial"] = "sn02"
                doc = self.run_document("R35", tables)
                self.assertIsNone(doc["summary"]["coverage_percent"])
                self.assertIsNone(doc["summary"]["meets_threshold"])

    def test_conflicting_duplicate_can_never_increase_numerator(self):
        tables = sample.cases()["R35"]["base"][0]
        delivery = tables["delivery"]
        delivery.insert(0, dict(delivery[0], id="COPY-EQ01", file_revision="V01"))
        doc = self.run_document("R35", tables)
        self.assertEqual(doc["summary"]["valid_assets"], 49)
        self.assertEqual(doc["rows"][0]["outcome"], "unknown")

    def test_wrong_unit_and_boolean_are_not_valid_capacity(self):
        for value in ({"value": True, "unit": "kW"}, {"value": 3500, "unit": "W"}, {"value": "3.5", "unit": "kW"}):
            with self.subTest(value=value):
                tables = sample.cases()["R35"]["base"][0]
                tables["delivery"][0]["fields"]["capacity_kw"] = value
                doc = self.run_document("R35", tables)
                self.assertEqual(doc["data"]["missing_assets"], ["EQ-01"])


if __name__ == "__main__":
    unittest.main()
