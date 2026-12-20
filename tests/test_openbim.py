"""Integration tests on synthetic files, including BCF readback by a separate library."""
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from servers import drafting, openbim, plans
from servers.catalog import ROOT, load, read_tools, validate_case
from servers.storage import Project


class FileWorkers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = read_tools()

    def setUp(self):
        directory = TemporaryDirectory(prefix=".test-")
        self.addCleanup(directory.cleanup)
        self.ctx = Project(directory.name, mode="plan_and_approve")
        for folder in ("openbim", "dxf"):
            for path in (ROOT / "examples" / folder).iterdir():
                if path.suffix in (".ifc", ".ids", ".json", ".dxf"):
                    key = path.stem if path.suffix != ".ids" else "w01"
                    self.ctx.put(path.suffix[1:], path.read_bytes(), key)

    def call(self, name, **args):
        worker = drafting if name in drafting.TOOLS else openbim
        result = worker.run(name, args, self.ctx)
        validate_case({"tool": name, "input": args, "output": result}, self.contracts)
        report = result["report_id"]
        validate_case({"tool": "read_report",
                       "input": {"report_id": report, "cursor": None, "limit": 100},
                       "output": self.ctx.page(report, None, 100)}, self.contracts)
        return result

    def proposal(self, result):
        with self.ctx.db() as con:
            return con.execute("SELECT * FROM proposals WHERE id=?",
                               (result["proposal_id"],)).fetchone()

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_three_schemas_and_classification(self):
        from ifcopenshell.validate import json_logger, validate

        for key, schema, items in [("legacy", "IFC2X3", 1), ("geometry", "IFC4", 3),
                                   ("infra", "IFC4X3_ADD2", 1), ("revised", "IFC4", 3)]:
            log = json_logger()
            validate(openbim._model(self.ctx.read(key)), log)
            self.assertEqual(log.statements, [])
            result = self.call("ifc_index", model_id=key)
            self.assertEqual((result["schema"], result["elements"]), (schema, items))
            index = self.ctx.json(result["index_id"])
            self.assertEqual(index["units"]["LENGTHUNIT"], "METRE")
            self.assertTrue(all(e["container"] for e in index["elements"]))
            self.assertEqual(index["sha256"], self.ctx.revision(key))
        result = self.call("bim_check_classification", model_id="geometry",
                           dictionary_id="dictionary", system="Uniclass")
        self.assertEqual((result["missing"], result["invalid"]), (1, 1))
        with self.assertRaises(ValueError):
            self.call("bim_check_classification", model_id="geometry",
                      dictionary_id="dictionary", system="OmniClass")

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_large_ifc_reports_keep_counts_and_last_page(self):
        # Valid STEP identifiers, no containers, classifications or fire ratings.
        prefix = self.ctx.read("walls").split(b"#7=")[0]
        walls = b"".join(f"#{j+20}=IFCWALL('{j:022d}',$,'W',$,$,$,$,$,.NOTDEFINED.);\n".encode()
                         for j in range(20_001))
        model = self.ctx.put("ifc", prefix + walls + b"ENDSEC;\nEND-ISO-10303-21;")
        for name, args, expected in (
            ("bim_check_classification", dict(system="Uniclass", dictionary_id="dictionary"),
             dict(missing=20_001, invalid=0)),
            ("ifc_index", {}, dict(elements=20_001)),
            ("ifc_validate_ids", dict(ids_id="w01"), dict(checked=20_001, failed=20_001)),
        ):
            with self.subTest(name=name):
                if name == "ifc_validate_ids" and not find_spec("ifctester"):
                    self.skipTest("Requires ifctester")
                result = self.call(name, model_id=model, **args)
                self.assertEqual({k: result[k] for k in expected}, expected)
                seen, cursor = set(), None
                while True:
                    page = self.ctx.page(result["report_id"], cursor, 100)
                    seen.update(r["subject"] for r in page["rows"])
                    cursor = page["next_cursor"]
                    if cursor is None:
                        break
                self.assertEqual(seen, {f"{j:022d}" for j in range(20_001)})
                self.assertEqual(len(page["rows"]), 1)

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_report_and_index_rollback_together(self):
        def counts():
            with self.ctx.db() as db:
                return tuple(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                             for table in ("assets", "reports", "evidence"))
        before = counts()
        for method in ("_report", "_put"):
            with self.subTest(method=method), patch.object(self.ctx, method, side_effect=ValueError("STOP")):
                with self.assertRaisesRegex(ValueError, "STOP"):
                    self.call("ifc_index", model_id="geometry")
                self.assertEqual(counts(), before)

    def test_model_scan_allows_worker_lease_updates_between_batches(self):
        row = dict(subject="wall", rule="W01", outcome="fail", detail="missing")

        def findings():
            yield from (row for _ in range(256))
            # A second connection must still be able to update the job's lease
            # while a long-running IFC worker scans the rest of the model.
            with self.ctx.db() as other:
                other.execute("PRAGMA busy_timeout=0")
                other.execute("UPDATE jobs SET updated=0 WHERE id='test-lease'")
                self.assertEqual(other.execute("SELECT count(*) FROM evidence").fetchone()[0], 0)
            yield row

        report, _ = self.ctx.model_report(findings())
        self.assertEqual(self.ctx.rows(report), [row] * 257)

    @unittest.skipUnless(find_spec("ifcopenshell") and find_spec("ifctester"), "Requires IFC/IDS readers")
    def test_bounded_ids_stream_for_500025_simulated_failures(self):
        # Simulate the validation library's result without allocating half a million entities.
        failure = dict(element=SimpleNamespace(GlobalId="1" * 22), reason="missing")
        facet = SimpleNamespace(failures=[failure] * 20_001)
        spec = SimpleNamespace(is_ifc_version=True, status=False, applicable_entities=range(20_001),
                               maxOccurs=None, requirements=[facet] * 25)
        rules = SimpleNamespace(specifications=[spec], validate=lambda *a, **kw: None)
        with patch("ifctester.ids.Ids.parse", return_value=rules):
            result = self.call("ifc_validate_ids", model_id="walls", ids_id="w01")
        self.assertTrue(result["truncated"])
        self.assertIn("IDS", result["scope_hint"])
        self.assertEqual([result[k] for k in ("failed", "checked", "report_count", "stored_count")],
                         [500_025, 500_025, 500_025, 25_000])
        with self.ctx.db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0], 25_000)
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_REPORT"):
            self.call("bcf_propose_topics", findings_id=result["report_id"], action="create", bcf_id=None)

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_oversized_index_from_400000_simulated_elements_returns_counts(self):
        class Wall:
            Name = "Synthetic wall"

            def __init__(self, step):
                self.step = step
                self.GlobalId = f"{step:022d}"

            def id(self):
                return self.step

            def is_a(self):
                return "IfcWall"

        project = openbim._model(self.ctx.read("walls"))
        def objects(kind):
            if kind == "IfcProject":
                return project.by_type(kind)
            self.assertIn(kind, ("IfcElement", "IfcRoot"))
            return (Wall(i) for i in range(400_000))
        model = SimpleNamespace(schema_identifier="IFC4", by_type=objects)
        with patch.object(openbim, "_model", return_value=model), \
                patch("ifcopenshell.util.element.get_container", new=lambda _: None):
            result = self.call("ifc_index", model_id="walls")
        self.assertTrue(result["truncated"])
        self.assertIsNone(result["index_id"])
        self.assertEqual([result[k] for k in ("elements", "report_count", "stored_count")],
                         [400_000, 400_000, 25_000])

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_oversized_delta_and_byte_limited_classification(self):
        with patch.object(openbim, "MAX_FILE", 24):
            result = self.call("qto_diff", before_id="geometry", after_id="revised",
                               measurement_id="measurement", tolerance_id="tolerance")
        self.assertTrue(result["truncated"])
        self.assertEqual((result["delta_id"], result["report_count"], result["stored_count"]), (None, 3, 3))
        self.assertEqual(self.ctx.report_info(result["report_id"]),
                         dict(truncated=True, report_count=3, stored_count=3))
        with patch("servers.storage.MAX_MODEL_EVIDENCE", 1):
            result = self.call("bim_check_classification", model_id="geometry",
                               dictionary_id="dictionary", system="Uniclass")
        self.assertEqual((result["report_count"], result["stored_count"]), (2, 0))
        self.assertEqual(self.ctx.page(result["report_id"], None, 100),
                         dict(rows=[], next_cursor=None, truncated=True, report_count=2, stored_count=0))

    @unittest.skipUnless(all(find_spec(p) for p in "ifcopenshell ifctester bcf".split()), "Requires ifcopenshell ifctester bcf")
    def test_ids_to_new_bcf(self):
        from bcf.bcfxml import load as load_bcf

        before = self.ctx.read("walls")
        ids = self.call("ifc_validate_ids", model_id="walls", ids_id="w01")
        self.assertEqual((ids["checked"], ids["failed"], ids["skipped"], ids["verdict"]),
                         (12, 2, 0, "fail"))
        expected = load(ROOT / "examples/ids-page.json")["output"]["rows"]
        self.assertCountEqual(self.ctx.rows(ids["report_id"]), expected)
        args = dict(findings_id=ids["report_id"], action="create", bcf_id=None)
        result = self.call("bcf_propose_topics", **args)
        self.assertEqual(result["topics"], 2)
        proposal = self.proposal(result)
        self.assertIsNone(proposal["source"])
        plan = plans.plan_actions(self.ctx, "issues", "absent", [result["proposal_id"]])
        commit = (self.ctx, plan["plan_id"], plan["plan_hash"], "demo-bcf")
        with self.assertRaisesRegex(ValueError, "HUMAN_APPROVAL_REQUIRED"):
            plans.execute_plan(*commit)
        plans.approve(self.ctx, plan["plan_id"], plan["plan_hash"])
        receipt = plans.execute_plan(*commit)
        self.assertEqual(receipt["state"], "committed")
        target = self.ctx.root / "readback.bcf"
        target.write_bytes(self.ctx.read("issues"))
        with load_bcf(target) as bcf:
            self.assertEqual(bcf.version.version_id, "3.0")
            self.assertIsNotNone(bcf.extensions)
            self.assertCountEqual([item.topic.title for item in bcf.topics.values()],
                                  [f"W01 | {r['subject']}" for r in expected])
            for guid, topic in bcf.topics.items():
                self.assertEqual(topic.topic.guid, guid)
                self.assertEqual(topic.topic.topic_status, "Open")
        self.assertEqual(self.ctx.read("walls"), before)
        with self.assertRaises(ValueError):
            self.call("bcf_propose_topics", **dict(args, action="close"))
        self.ctx.mode = "read_only"
        with self.assertRaises(ValueError):
            self.call("bcf_propose_topics", **args)

    @unittest.skipUnless(find_spec("ifcopenshell") and find_spec("ifctester"), "Requires ifcopenshell ifctester")
    def test_ids_coverage_and_xml_guard(self):
        raw = self.ctx.read("w01")
        mismatch = self.call("ifc_validate_ids", model_id="infra", ids_id="w01")
        self.assertEqual((mismatch["verdict"], mismatch["skipped"]), ("incomplete", 1))
        for scope in [raw.replace(b"IFCWALL", b"IFCDOOR"),
                      raw.replace(b'minOccurs="1" maxOccurs="unbounded"', b'minOccurs="0" maxOccurs="0"')]:
            result = self.call("ifc_validate_ids", model_id="walls", ids_id=self.ctx.put("ids", scope))
            self.assertEqual((result["verdict"], result["failed"]), ("fail", 0))
        for bad in [b"<!DOCTYPE ids>" + raw, raw.replace(b"ifcVersion", b"badKey")]:
            with self.assertRaises(ValueError):
                self.call("ifc_validate_ids", model_id="walls", ids_id=self.ctx.put("ids", bad))

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_clashes(self):
        args = dict(federation_id="federation", set_a_id="set0", set_b_id="set1",
                    kind="hard", threshold_mm=0, tolerance_mm=2)
        result = self.call("bim_detect_clashes", **args)
        self.assertEqual((result["hits"], result["unresolved"]), (1, 0))
        pair, = self.ctx.json(result["pairs_id"])["pairs"]
        self.assertEqual((pair["storey"], pair["distance_mm"]), ("L1", 200))
        clearance = dict(args, kind="clearance", set_b_id="set2", threshold_mm=50, tolerance_mm=0)
        result = self.call("bim_detect_clashes", **clearance)
        self.assertEqual(self.ctx.json(result["pairs_id"])["pairs"][0]["distance_mm"], 40)
        self.assertEqual(self.call("bim_detect_clashes", **dict(clearance, threshold_mm=30))["hits"], 0)
        missing = self.ctx.put("json", {"guids": ["1wE$hDwmrJPxLCXJFCUxya"]})
        self.assertEqual(self.call("bim_detect_clashes", **dict(args, set_b_id=missing))["unresolved"], 1)
        stale = self.ctx.json("federation")
        stale["models"][0]["sha256"] = "0" * 64
        for invalid in [dict(args, federation_id=self.ctx.put("json", stale)), dict(args, kind="soft")]:
            with self.assertRaises(ValueError):
                self.call("bim_detect_clashes", **invalid)

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_quantity_diff(self):
        args = dict(before_id="geometry", after_id="revised", measurement_id="measurement",
                    tolerance_id="tolerance")
        delta = self.call("qto_diff", **args)
        self.assertEqual([delta[k] for k in ("added", "removed", "changed", "ambiguous")], [1, 1, 1, 0])
        changes = self.ctx.json(delta["delta_id"])["changes"]
        change, = [r for r in changes if r["state"] == "changed"]
        self.assertAlmostEqual(change["after"]["NetSideArea"] - change["before"]["NetSideArea"], 0.3)
        key = self.ctx.put("json", {"absolute": {"NetSideArea": 0.5}})
        self.assertEqual(self.call("qto_diff", **dict(args, tolerance_id=key))["changed"], 0)
        missing = self.ctx.put("ifc", self.ctx.read("geometry").replace(b"NetSideArea", b"GrossSideArea"))
        self.assertEqual(self.call("qto_diff", **dict(args, after_id=missing))["ambiguous"], 3)

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_quantity_diff_inclusive_decimal_threshold(self):
        original = self.ctx.read("geometry")
        def snapshot(value):
            return self.ctx.put("ifc", original.replace(b"6.,$);", value + b",$);", 1))
        tolerance = self.ctx.put("json", {"absolute": {"NetSideArea": 0.1}})
        for a, b, changed in ((b"1.1", b"1.2", 0), (b"1.2", b"1.3", 0),
                              (b"1.3", b"1.2", 0), (b"1.2", b"1.300001", 1)):
            with self.subTest(a=a, b=b):
                result = self.call("qto_diff", before_id=snapshot(a), after_id=snapshot(b),
                                   measurement_id="measurement", tolerance_id=tolerance)
                self.assertEqual(result["changed"], changed)

    @unittest.skipUnless(find_spec("ezdxf"), "Requires ezdxf")
    def test_layer_proposal_is_a_copy(self):
        raw = self.ctx.read("plan")
        result = self.call("cad_audit", drawing_id="plan", standard_id="standard")
        self.assertEqual((result["deviations"], result["unsupported"]), (2, 0))
        args = dict(drawing_id="plan", revision=self.ctx.revision("plan"), layer_table_id="layers")
        result = self.call("cad_propose_layers", **args)
        self.assertEqual(result["affected"], 2)
        proposal = self.proposal(result)
        self.assertEqual(proposal["source"], "plan")
        copy = self.ctx.put("dxf", proposal["data"])
        audit = self.call("cad_audit", drawing_id=copy, standard_id="standard")
        self.assertEqual(audit["deviations"], 0)
        self.assertEqual(self.ctx.read("plan"), raw)
        for changes in [[{"name": "LOCKED", "color": 4}], [{"name": "A-WALL", "command": "no"}]]:
            key = self.ctx.put("json", {"layers": changes})
            with self.assertRaises(ValueError):
                self.call("cad_propose_layers", **dict(args, layer_table_id=key))
        with self.assertRaises(ValueError):
            self.call("cad_propose_layers", **dict(args, revision="old"))
