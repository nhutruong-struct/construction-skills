"""Exercise the local stage-only adapters against real IFC and DXF fixtures."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest

from servers.catalog import ROOT, read_tools, validate_case
from servers.drafting import _drawing
from servers.extras import run
from servers.openbim import _model
from servers.storage import Project
from servers import runtime


class ExtraWorkers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tools = read_tools()

    def setUp(self):
        directory = TemporaryDirectory(prefix=".test-")
        self.addCleanup(directory.cleanup)
        self.ctx = Project(directory.name, mode="plan_and_approve")

    def call(self, name, **args):
        result = run(name, args, self.ctx)
        validate_case({"tool": name, "input": args, "output": result}, self.tools)
        return result

    def proposal(self, result, source):
        with self.ctx.db() as db:
            proposal = db.execute("SELECT * FROM proposals WHERE id=?", (result["proposal_id"],)).fetchone()
            self.assertEqual(db.execute("SELECT count(*) FROM plans").fetchone()[0], 0)
        self.assertEqual(proposal["source"], source)
        self.assertEqual(proposal["rev"], self.ctx.revision(source))
        return proposal["data"]

    def batch(self, items, space="model", revision=None):
        key = self.ctx.put("dxf", (ROOT / "examples/dxf/plan.dxf").read_bytes(), "plan")
        return self.call("cad_propose_entities", drawing_id=key, revision=revision or self.ctx.revision(key),
                         batch_id=self.ctx.put("json", items), space=space)

    @unittest.skipUnless(find_spec("ezdxf"), "Requires ezdxf")
    def test_dxf_batch_and_paper_layout(self):
        ops = [
            {"op": "insert", "layer": "A-WALL", "block": "D01", "point": [10, 20]},
            {"op": "hatch", "layer": "A-WALL", "points": [[0, 0], [40, 0], [0, 30]]},
            {"op": "dim", "layer": "A-WALL", "base": [0, 50], "a": [0, 0], "b": [40, 0]},
        ]
        result = self.batch(ops)
        self.assertEqual(result["affected"], 3)
        doc = _drawing(self.proposal(result, "plan"))
        original = _drawing(self.ctx.read("plan"))
        self.assertEqual(Counter(e.dxftype() for e in doc.modelspace()) -
                         Counter(e.dxftype() for e in original.modelspace()),
                         {"INSERT": 1, "HATCH": 1, "DIMENSION": 1})
        self.assertEqual(doc.modelspace().query("INSERT")[-1].dxf.name, "D01")
        self.assertEqual(doc.modelspace().query("DIMENSION")[0].get_measurement(), 40)
        result = self.batch([{"op": "layout", "name": "A102"}, ops[0]], "paper")
        doc = _drawing(self.proposal(result, "plan"))
        self.assertNotIn("A102", original.layouts)
        self.assertEqual(doc.layouts.get("A102").query("INSERT")[0].dxf.name, "D01")

    @unittest.skipUnless(find_spec("ezdxf"), "Requires ezdxf")
    def test_invalid_dxf_batches_do_not_stage(self):
        insert = {"op": "insert", "layer": "A-WALL", "block": "D01", "point": [0, 1]}
        for bad in ({"op": "layout", "name": "A102"}, {"op": "script"},
                    {**insert, "layer": "LOCKED"}, {**insert, "block": "*Model_Space"},
                    {**insert, "point": [True, 2]}, {**insert, "extra": "ignored"},
                    {"op": "hatch", "layer": "A-WALL", "points": [[0, 0], [1, 1], [0, 1], [1, 0]]},
                    {"op": "dim", "layer": "A-WALL", "base": [1, 1], "a": [0, 0], "b": [0, 1]}):
            with self.subTest(op=bad), self.assertRaises(ValueError):
                self.batch([insert, bad])
        with self.assertRaises(ValueError):
            self.batch([insert], revision="stale")
        with self.assertRaises(ValueError):
            self.batch([{"op": "layout", "name": "A101"}], "paper")
        with self.ctx.db() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)

    def test_clashes_are_connected_only_with_matching_keys(self):
        pairs = [dict(a=f"A{i}", b="B", storey=level, system=system, kind="hard", point_m=[x, 0, 0])
                 for i, (level, system, x) in enumerate([
                     ("L1", "S1", 0), ("L1", "S1", .4), ("L1", "S1", .8),
                     ("L2", "S1", .4), ("L1", "S2", .4), ("L1", "S1", 1.6)])]
        key = self.ctx.put("json", {"pairs": pairs, "unresolved": ["missing-geometry"]})
        result = self.call("bim_group_clashes", pairs_id=key, grouping="storey_system", radius_mm=500)
        groups = self.ctx.json(result["groups_id"])["groups"]
        self.assertEqual(result["groups"], 4)
        self.assertCountEqual([g["members"] for g in groups], [[0, 1, 2], [3], [4], [5]])
        self.assertEqual(Counter(r["outcome"] for r in self.ctx.rows(result["report_id"])),
                         {"fail": 6, "unknown": 1})
        pairs[0]["point_m"] = [2, 4]
        with self.assertRaises(ValueError):
            self.call("bim_group_clashes", pairs_id=self.ctx.put("json", {"pairs": pairs}),
                      grouping="storey", radius_mm=500)

    def test_rule_pack_scope_and_unknowns(self):
        facts = [{"subject": "A", "count": {"unit": "items", "value": 2}},
                 {"subject": "B", "count": {"unit": "items", "value": 1}},
                 {"subject": "C", "count": {"unit": "boxes", "value": 2}}, {"subject": "D"}]
        rule = dict(id="R1", field="count", op="min", value=2, unit="items", source="Synthetic-only")
        scope = dict(jurisdiction="DEMO", edition="01")
        args = dict(model_id=self.ctx.put("json", facts), rulepack_id=self.ctx.put("json", {**scope, "rules": [rule]}))
        result = self.call("design_check_rules", **args, **scope)
        self.assertEqual((result["passed"], result["failed"], result["unknown"]), (1, 1, 2))
        with self.assertRaises(ValueError):
            self.call("design_check_rules", **args, jurisdiction="DEMO", edition="02")
        args["rulepack_id"] = self.ctx.put("json", {**scope, "rules": [rule, rule]})
        with self.assertRaises(ValueError):
            self.call("design_check_rules", **args, **scope)

    def test_actionable_worker_errors_do_not_echo_source_data(self):
        def rejected(tool, expected, **args):
            with self.assertRaises(ValueError) as raised:
                runtime.run(self.ctx, tool, args)
            message = runtime.safe_error(raised.exception)
            self.assertRegex(message, expected)
            self.assertNotIn("PRIVATE_INPUT", message)
            self.assertNotIn("INPUT_OR_WORKER_ERROR", message)

        ledger = dict(role_id="vn-site-qa-qc", as_of="2026-12-18")
        for raw in (b"PRIVATE_INPUT\xff", "PRIVATE_INPUT".encode("utf-16"),
                    "PRIVATE_INPUT".encode("utf-16-le")):
            rejected("records_check", "LEDGER_ENCODING_UTF8_REQUIRED.*CSV UTF-8",
                     ledger_id=self.ctx.put("csv", raw), **ledger)
        for role in ("vn-no-such-role", "other"):
            rejected("records_check", "UNKNOWN_ROLE.*mã nghề", ledger_id=self.ctx.put("csv", b"PRIVATE_INPUT"),
                     role_id=role, as_of="2026-12-18")
        for spec, expected in (({"jurisdiction": "DEMO"}, "edition"),
                               ({"jurisdiction": "DEMO", "edition": "01", "rules": [{"id": "R1"}]}, "field")):
            rejected("design_check_rules", "RULEPACK_FIELD_MISSING.*" + expected, jurisdiction="DEMO",
                     edition="01", model_id=self.ctx.put("json", [{"subject": "PRIVATE_INPUT"}]),
                     rulepack_id=self.ctx.put("json", spec))
        pair = dict(a="PRIVATE_INPUT", b="B", kind="hard", storey="L1", system="MEP", point_m=[1, 2, 3])
        for field in pair:
            bad = {k: v for k, v in pair.items() if k != field}
            rejected("bim_group_clashes", f"CLASH_PAIR_FIELD_MISSING.*{field}.*2",
                     grouping="storey_system", radius_mm=100, pairs_id=self.ctx.put("json", {"pairs": [pair, bad]}))
        if not find_spec("ezdxf"):
            with self.subTest(tool="cad_audit"):
                self.skipTest("Requires ezdxf")
            return
        for raw in (b"PRIVATE_INPUT\xff", "PRIVATE_INPUT".encode("utf-16"), "PRIVATE_INPUT".encode("utf-16-le")):
            rejected("cad_audit", "DXF_ENCODING_UTF8_REQUIRED.*UTF-8",
                     drawing_id=self.ctx.put("dxf", raw), standard_id="standard")
        drawing = self.ctx.put("dxf", (ROOT / "examples/dxf/plan.dxf").read_bytes())
        rejected("cad_audit", "DXF_LAYER_FIELD_MISSING.*name.*1",
                 drawing_id=drawing, standard_id=self.ctx.put("json", {"layers": [{"color": 2}]}))
        rejected("cad_audit", "JSON_INVALID.*dòng 1.*cột 1",
                 drawing_id=drawing, standard_id=self.ctx.put("json", b"PRIVATE_INPUT"))

    @unittest.skipUnless(find_spec("ifcopenshell"), "Requires ifcopenshell")
    def test_ifc_patch_reopens_without_mutating_source(self):
        data = (ROOT / "examples/openbim/walls.ifc").read_bytes()
        key = self.ctx.put("ifc", data)
        wall = _model(data).by_type("IfcWall")[0]
        change = dict(guid=wall.GlobalId, attribute="Name", before=wall.Name, after="Tường mẫu")

        def patch(changes, schema="IFC4"):
            return self.call("ifc_propose_conversion", model_id=key,
                             mapping_id=self.ctx.put("json", changes), schema=schema)

        result = patch([change])
        self.assertEqual(result["losses"], 0)
        self.assertEqual(self.ctx.read(key), data)
        reopened = _model(self.proposal(result, key))
        self.assertEqual(reopened.by_guid(change["guid"]).Name, change["after"])
        self.assertEqual(len(reopened.by_type("IfcWall")), 12)
        for invalid in ([change, change], [{**change, "attribute": "GlobalId"}],
                        [{**change, "before": "stale"}], [{**change, "guid": "0" * 22}]):
            with self.assertRaises(ValueError):
                patch(invalid)
        with self.assertRaises(ValueError):
            patch([change], "IFC2X3")


if __name__ == "__main__":
    unittest.main()
