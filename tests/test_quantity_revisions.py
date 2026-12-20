"""Tender alternatives, conserved GUID changes and actual IFC quantity read-back."""

from copy import deepcopy
from importlib.util import find_spec
import unittest

from examples.workbench import quantity_revisions as sample
from examples.workbench.extended import Scratch
from servers import runtime
from servers.quantity_revisions import review
from servers.storage import encode, valid_id


HEADER = dict(project="DEMO", scope="B", revision="A", as_of="2026-07-31", mode="sample")


def _row(doc, key):
    row, = [r for r in doc["rows"] if r["subject"] == key]
    return row


def _tables(code, phase="base"):
    return deepcopy(sample.cases()[code][phase][0])


def _ifc(quantities):
    import ifcopenshell

    model = ifcopenshell.file(schema="IFC4")
    unit = model.create_entity("IfcSIUnit", UnitType="VOLUMEUNIT", Name="CUBIC_METRE")
    units = model.create_entity("IfcUnitAssignment", Units=[unit])
    model.create_entity("IfcProject", GlobalId=sample.guid(100), Name="Synthetic quantity review", UnitsInContext=units)
    for index, line in enumerate(quantities, 1):
        element = model.create_entity("IfcWall", GlobalId=line["guid"], Name=line["id"])
        value = model.create_entity("IfcQuantityVolume", Name="NetVolume", Unit=unit, VolumeValue=float(line["quantity"]))
        qto = model.create_entity("IfcElementQuantity", GlobalId=sample.guid(100+index), Name="Qto", Quantities=[value])
        model.create_entity("IfcRelDefinesByProperties", GlobalId=sample.guid(200+index),
                            RelatedObjects=[element], RelatingPropertyDefinition=qto)
    return model.to_string().encode("utf-8")


class QuantityRevisions(unittest.TestCase):
    def exercise(self, code, tables):
        original = deepcopy(tables)
        result = review(code, HEADER, tables)
        self.assertEqual(tables, original)
        encode(result)
        ids = {table: {item["id"] for item in rows} for table, rows in tables.items()}
        keys = set()
        for row in result["rows"]:
            valid_id(row["rule"])
            self.assertTrue(row["recipient"].strip())
            self.assertTrue(row["links"])
            self.assertNotIn((row["subject"], row["rule"]), keys)
            keys.add((row["subject"], row["rule"]))
            for table, item in row["links"]:
                self.assertIn(item, ids[table])
        return result

    def test_six_example_variants_and_other_lines(self):
        for code, spec in sample.cases().items():
            for phase in ("base", "invalid", "revised"):
                with self.subTest(code=code, phase=phase):
                    tables, expected = spec[phase]
                    doc = self.exercise(code, tables)
                    for path, wanted in expected.items():
                        result = doc
                        for segment in path.split("."):
                            result = result[int(segment)] if isinstance(result, list) else result[segment]
                        self.assertEqual(result, wanted, path)
                    held = [r["subject"] for r in doc["rows"] if r["outcome"] != "pass"]
                    self.assertEqual(held, [spec["key"]] if phase == "invalid" else [])

    def test_tender_precise_issue_order_not_file_order_and_old_offer_retained(self):
        tables = _tables("R12")
        tables["addenda"].reverse()
        doc = self.exercise("R12", tables)
        pipe = _row(doc, "PIPE-A")
        self.assertEqual([item["quantity"] for item in doc["data"]["chains"]["PIPE-A"]], [240, 265, 270])
        self.assertEqual((pipe["from_base_vnd"], pipe["last_step_vnd"]), (11_400_000, 1_900_000))
        self.assertEqual([item["state"] for item in pipe["offers"]], ["historical", "matched"])

    def test_tender_priority_must_use_both_candidates_and_a_valid_date(self):
        for patch in (dict(candidates=["PL-02"]), dict(decided_on="2026-07-25"), dict(selected_revision="PL-03"),
                      dict(confirmed=False), dict(area="T09")):
            with self.subTest(patch=patch):
                tables = _tables("R12", "revised")
                tables["decisions"][0].update(patch)
                doc = self.exercise("R12", tables)
                self.assertEqual(_row(doc, "PIPE-A")["outcome"], "unknown")
                self.assertEqual([r["boq_code"] for r in doc["data"]["procurement"]], ["VALVE-B"])

    def test_tender_wrong_spec_units_scope_and_price_remain_local(self):
        for patch in (dict(spec="Ống DN80"), dict(unit="kg"), dict(area="T09"),
                      dict(unit_price_vnd=True), dict(quantity=-1)):
            with self.subTest(patch=patch):
                tables = _tables("R12")
                tables["addenda"][1].update(patch)
                doc = self.exercise("R12", tables)
                self.assertIsNone(_row(doc, "PIPE-A")["quantity"])
                self.assertEqual(_row(doc, "VALVE-B")["quantity"], 4)

    def test_tender_gap_cycle_and_duplicate_revision_keep_the_line_open(self):
        for patch in (dict(replaces="UNKNOWN"), dict(replaces="PL-02"), dict(revision="PL-02")):
            with self.subTest(patch=patch):
                tables = _tables("R12")
                tables["addenda"][0].update(patch)
                if patch.get("replaces") == "PL-02":
                    tables["addenda"][0]["issued_on"] = "2026-07-28"
                self.assertEqual(_row(self.exercise("R12", tables), "PIPE-A")["outcome"], "unknown")

    def test_tender_stale_quantity_and_wrong_offer_date_do_not_feed_procurement(self):
        tables = _tables("R12")
        tables["offers"][1].update(quantity=240, submitted_on="2026-07-25")
        doc = self.exercise("R12", tables)
        self.assertEqual(_row(doc, "PIPE-A")["quantity"], 270)
        self.assertEqual(_row(doc, "PIPE-A")["offers"][1]["state"], "hold")
        self.assertNotIn("PIPE-A", {row["boq_code"] for row in doc["data"]["procurement"]})

    def test_split_wrong_quantity_unit_area_or_revision_keeps_independent_new_quantity(self):
        for patch in (dict(quantity=8), dict(unit="m2"), dict(area="B5"), dict(model_revision="R04")):
            with self.subTest(patch=patch):
                tables = _tables("R14")
                tables["after"][1].update(patch)
                doc = self.exercise("R14", tables)
                self.assertEqual(_row(doc, "SPLIT-12")["outcome"], "unknown")
                self.assertEqual(_row(doc, "ADD-02")["verified_delta"], 2)
                self.assertEqual(doc["data"]["forecast_changes"][0]["delta_vnd"], 4_000_000)

    def test_merge_preserves_quantity_with_reversed_snapshots(self):
        tables = _tables("R14")
        for line in tables["before"]:
            line["model_revision"] = "R03"
        for line in tables["after"][:2]:
            line["model_revision"] = "R02"
        old, new = tables["before"], tables["after"]
        tables["before"], tables["after"] = new[:2], old + new[2:]
        group, mapping = tables["groups"][0], tables["mappings"][0]
        group.update(kind="merge", before_ids=["Q-NEW-A", "Q-NEW-B"], after_ids=["Q-OLD"])
        mapping.update(before_ids=["Q-NEW-A", "Q-NEW-B"], after_ids=["Q-OLD"])
        doc = self.exercise("R14", tables)
        self.assertEqual(_row(doc, "SPLIT-12")["verified_delta"], 0)
        self.assertEqual(_row(doc, "ADD-02")["verified_delta"], 2)

    def test_single_guid_rename_is_not_an_addition(self):
        tables = _tables("R14")
        tables["after"].pop(1)
        tables["after"][0]["quantity"] = 12
        tables["groups"][0].update(kind="rename", after_ids=["Q-NEW-A"])
        tables["mappings"][0]["after_ids"] = ["Q-NEW-A"]
        doc = self.exercise("R14", tables)
        self.assertEqual((_row(doc, "SPLIT-12")["change_kind"], _row(doc, "SPLIT-12")["verified_delta"]),
                         ("rename", 0))
        self.assertEqual(doc["data"]["forecast_changes"][0]["quantity_delta"], 2)

    def test_duplicate_guid_or_certificate_does_not_increase_quantity(self):
        tables = _tables("R14")
        tables["after"].append(dict(tables["after"][0], id="Q-COPY"))
        doc = self.exercise("R14", tables)
        self.assertIsNone(_row(doc, "SPLIT-12")["verified_delta"])
        self.assertEqual(doc["summary"]["verified_design_delta_m3"], 2)
        tables = _tables("R14")
        tables["certificates"].append(dict(tables["certificates"][0], id="BB-K5-copy"))
        row = _row(self.exercise("R14", tables), "SPLIT-12")
        self.assertEqual((row["design_state"], row["prior_certificate_state"]), ("verified", "hold"))
        self.assertIsNone(row["prior_accepted_quantity"])
        self.assertIsNone(row["proposed_payment_vnd"])

    @unittest.skipUnless(find_spec("ifcopenshell"), "optional IFC reader")
    def test_actual_qto_diff_through_runtime_then_reconcile_approved_mapping(self):
        project = Scratch("read_only")
        self.addCleanup(project.connection.close)
        tables = _tables("R14")
        for role in ("before", "after"):
            project.put("ifc", _ifc(tables[role]), role)
        project.put("json", {"measures": {"NetVolume": "m3"}}, "m3")
        project.put("json", {"absolute": {"NetVolume": 0}}, "tolerance")
        receipt = runtime.run(project, "qto_diff", dict(before_id="before", after_id="after",
                                                     measurement_id="m3", tolerance_id="tolerance"))
        self.assertEqual((receipt["removed"], receipt["added"], receipt["ambiguous"]), (1, 3, 0))
        physical = project.json(receipt["delta_id"])
        self.assertEqual(physical["units"], {"NetVolume": "m3"})
        values = {line["guid"]: line for line in physical["changes"]}
        for role in ("before", "after"):
            for row in tables[role]:
                qty = values[row["guid"]][role]["NetVolume"]
                self.assertEqual(qty, row["quantity"])
                row.update(quantity=qty, record=f'{receipt["delta_id"]}/{row["guid"]}')
        doc = self.exercise("R14", tables)
        self.assertEqual(_row(doc, "SPLIT-12")["verified_delta"], 0)
        self.assertEqual(_row(doc, "ADD-02")["verified_delta"], 2)
        self.assertEqual(doc["data"]["forecast_changes"][0]["delta_vnd"], 4_000_000)

    def test_missing_table_and_repeated_row_id_are_hard_rejections(self):
        tables = _tables("R12")
        del tables["offers"]
        with self.assertRaisesRegex(ValueError, "QUANTITY_REVISIONS_INPUT"):
            review("R12", HEADER, tables)
        tables = _tables("R14")
        tables["before"].append(dict(tables["before"][0]))
        with self.assertRaisesRegex(ValueError, "QUANTITY_REVISIONS_DUPLICATE_ID"):
            review("R14", HEADER, tables)


if __name__ == "__main__":
    unittest.main()
