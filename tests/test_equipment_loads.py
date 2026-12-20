"""No CSI software needed. Each product uses its own source fields and run log."""
from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import csi_chain as chain, equipment_loads as sample, extended
from servers import equipment_loads, runtime
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31")


def review(tables):
    return equipment_loads.review("R27", HEADER, tables)


def current(tables):
    tables["runs"] = [sample.receipt(tables["model"][0], tables["assignments"])]
    return review(tables)


class EquipmentLoads(unittest.TestCase):
    def test_independent_numbers_and_unchanged_floor(self):
        spec = sample.cases()["R27"]
        independent = None
        for stage in ("base", "invalid", "revised"):
            tables, expected = spec[stage]
            saved = encode(tables)
            doc = review(tables)
            self.assertEqual(encode(tables), saved)
            for path, value in expected.items():
                node = doc
                for k in path.split("."):
                    node = node[int(k)] if k.isdecimal() else node[k]
                self.assertEqual(node, value, path)
            main, other = doc["rows"]
            self.assertEqual((main["subject"], main["level"], main["delta_kn"]),
                             ("EQ-01", "L1", 3.2 if stage == "invalid" else 0))
            self.assertEqual((other["subject"], other["level"], other["expected_kn"]), ("EQ-02", "L2", 8))
            if independent:
                self.assertEqual(other["outcome"], "pass")
                self.assertEqual(independent, doc["data"]["supports"][2])
            independent = doc["data"]["supports"][2]
            for row in doc["rows"]:
                self.assertTrue(row["links"] and row["recipient"])
                for table, key in row["links"]:
                    self.assertIn(key, {r["id"] for r in tables[table]})

    def test_changed_inputs_require_same_revision_and_fingerprint(self):
        t = sample.sources("pending")
        doc = review(t)
        self.assertEqual(doc["summary"]["matched"], 2)
        self.assertEqual(doc["summary"]["stale"], 1)
        self.assertFalse(doc["summary"]["results_ready"])
        t["runs"][0]["revision"] = "K05"
        self.assertEqual(review(t)["data"]["run_state"], "stale")
        self.assertTrue(current(t)["summary"]["results_ready"])
        t["assignments"].reverse()
        self.assertTrue(review(t)["summary"]["results_ready"])
        t["assignments"][0]["value"] = 7.95
        self.assertEqual(review(t)["data"]["run_state"], "stale")

    def test_orphan_duplicate_and_swapped_supports(self):
        for change in (dict(support_id="S99"), dict(level="L2"), dict(axis="Local"),
                       dict(load_case="OTHER"), dict(component="Fx"), dict(member_id="M21"),
                       dict(equipment_id="EQ-02"), dict(unit="kg"), dict(value=True)):
            t = sample.sources()
            t["assignments"][0].update(change)
            doc = current(t)
            self.assertEqual([r["outcome"] for r in doc["rows"]], ["unknown", "pass"], change)
            self.assertFalse(doc["summary"]["results_ready"])
        t = sample.sources()
        t["assignments"].append(dict(t["assignments"][0], id="COPY"))
        self.assertIsNone(current(t)["rows"][0]["delta_kn"])
        t = sample.sources()
        t["assignments"][0]["value"], t["assignments"][1]["value"] = 4, 6
        row = current(t)["rows"][0]
        self.assertEqual((row["outcome"], row["delta_kn"], row["changed_supports"]), ("fail", 0, 2))

    def test_signed_newtons_and_explicit_mass_factor(self):
        t = sample.sources()
        t["model"][0].update(unit="N", sign=-1)
        for row in t["assignments"]:
            row.update(value=-1000*row["value"], unit="N")
        self.assertTrue(current(t)["summary"]["results_ready"])
        t["equipment"][0].update(quantity_kind="mass", unit="kg", value=1000)
        self.assertFalse(review(t)["summary"]["results_ready"])
        t["equipment"][0].update(kn_per_kg=0.01, factor_source="DEMO-ONLY")
        self.assertTrue(review(t)["summary"]["results_ready"])
        t["equipment"][0]["kn_per_kg"] = False
        self.assertIsNone(review(t)["rows"][0]["expected_kn"])

    def test_allocation_and_profiles_need_confirmed_sources(self):
        for product, field in (("ETABS", "grid"), ("SAFE", "point"),
                               ("SAP2000", "node_j"), ("CSiBridge", "stage")):
            t = sample.sources(product=product)
            self.assertTrue(review(t)["summary"]["results_ready"])
            for change in ({field: "OTHER"}, dict(share_pct=55), dict(share_pct=-60),
                           dict(confirmed_by=""), dict(station=""), dict(share_pct=True),
                           dict(equipment_source="MEP-12"), dict(equipment_issue="M02")):
                changed = deepcopy(t)
                changed["supports"][0].update(change)
                self.assertEqual([r["outcome"] for r in review(changed)["rows"]], ["unknown", "pass"])

    def test_missing_log_and_wrong_project(self):
        for change in (None, dict(status="failed"), dict(version="another"), dict(sign=True), dict(axis="X"),
                       dict(combination="U02"), dict(calculated_at="2026-07-05T10:00:00+07:00")):
            t = sample.sources()
            if change is None:
                t["runs"].clear()
            else:
                t["runs"][0].update(change)
            doc = review(t)
            self.assertFalse(doc["summary"]["results_ready"])
            self.assertTrue(all(r["delta_kn"] is None for r in doc["data"]["supports"]))
        t = sample.sources()
        t["runs"][0]["id"] = "unrelated-run"
        self.assertEqual(review(t)["summary"]["stale"], 1)
        with self.assertRaisesRegex(ValueError, "CSI_LOAD_SCOPE"):
            equipment_loads.review("R27", dict(HEADER, scope="C"), sample.sources())


class CSIEquipmentChain(unittest.TestCase):
    def setUp(self):
        self.ctx = extended.Scratch("read_only")
        self.addCleanup(self.ctx.connection.close)

    def imported(self, source):
        return runtime.run(self.ctx, chain.IMPORT, chain.import_args(self.ctx, source))["result_id"]

    def paired(self, product, changed):
        before = chain.extract(product, "K04")
        args = dict(before_id=self.imported(before), after_id=self.imported(changed),
                    member_map_id=self.ctx.put("json", before["members"]),
                    comparison_id=self.ctx.put("json", before["policy"]))
        return self.ctx.json(runtime.run(self.ctx, chain.COMPARE, args)["result_id"])

    def test_two_runs_per_product_and_signed_handoff(self):
        result = chain.run()
        self.assertEqual(result["summary"], dict(products=4, imports=8, calls=17, transfer_delta_kn=15,
                                                 matched=3, differences=1))
        for product, delta in (("ETABS", 5), ("SAFE", -10), ("SAP2000", 2), ("CSiBridge", -1)):
            details = result["products"][product]
            self.assertEqual(details["delta_kn"], delta)
            self.assertEqual(len({r["run_id"] for r in details["runs"]}), 2)
            self.assertEqual(len({r["assignments_sha256"] for r in details["runs"]}), 2)
            self.assertEqual({r["status"] for r in details["runs"]}, {"completed"})
        self.assertEqual(result["products"]["ETABS"]["stale_drawings"], 1)
        self.assertEqual(result["transfer"]["source_value"], "435000")
        self.assertEqual(result["transfer"]["target_unit"], "kN")
        sources = {(s["product"], s["args"]["analysis_revision"]): s["result_id"]
                   for s in result["steps"] if s["tool"] == chain.IMPORT}
        transfer = result["steps"][-1]["args"]
        self.assertEqual(transfer["analysis_export_id"], sources["ETABS", "K04"])
        self.assertEqual(transfer["receiving_table_id"], sources["SAFE", "K04"])

    def test_no_import_of_stale_runs_or_unbound_export(self):
        for product in chain.VALUES:
            for stage in ("pending", "invalid"):
                fixture = chain.extract(product, "K05")
                fixture["mapping"]["load_evidence"] = sample.sources(stage, product)
                with self.assertRaisesRegex(ValueError, "CSI_RESULTS_NOT_CURRENT"):
                    self.imported(fixture)
            fixture = chain.extract(product, "K05")
            fixture["rows"][0]["value"] += 1
            with self.assertRaisesRegex(ValueError, "CSI_RUN_TABLE_CHANGED"):
                self.imported(fixture)
            fixture = chain.extract(product, "K05")
            fixture["mapping"]["version"] = "other"
            with self.assertRaisesRegex(ValueError, "CSI_RUN_EVIDENCE_MISMATCH"):
                self.imported(fixture)
            fixture["mapping"].pop("load_evidence")
            with self.assertRaisesRegex(ValueError, "CSI_MISSING_RUN_EVIDENCE"):
                self.imported(fixture)

    def test_row_location_and_case_are_specific_to_each_product(self):
        for product, changes in (("SAP2000", dict(node_i="J4", node_j="I4")),
                                 ("CSiBridge", dict(stage="ST-02")),
                                 ("CSiBridge", dict(station="0+410")),
                                 ("SAFE", dict(point="P5")),
                                 ("ETABS", dict(axis="Local")),
                                 ("ETABS", dict(combination="U02")),
                                 ("ETABS", dict(unit="kN"))):
            with self.subTest(product=product, change=changes):
                source = chain.extract(product, "K05")
                source["rows"][3].update(changes)
                log = source["mapping"]["load_evidence"]["runs"][0]
                log["output_sha256"] = sha256(encode(source["rows"])).hexdigest()
                doc = self.paired(product, source)
                self.assertEqual(doc["summary"], dict(matched=3, differences=0, unresolved=1))
                self.assertIsNone(next(r["delta"] for r in doc["rows"] if r["subject"] == "C04"))

    def test_receiving_table_must_refer_to_this_export(self):
        etabs = chain.extract("ETABS", "K04")
        args = dict(analysis_export_id=self.imported(etabs),
                    receiving_table_id=self.imported(chain.extract("SAFE", "K04", "different-import")),
                    member_map_id=self.ctx.put("json", etabs["members"]),
                    comparison_id=self.ctx.put("json", etabs["policy"]))
        with self.assertRaisesRegex(ValueError, "CSI_RECEIVING_RUN_MISMATCH"):
            runtime.run(self.ctx, chain.TRANSFER, args)
