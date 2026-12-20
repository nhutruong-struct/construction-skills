"""Two synthetic cut-offs. No active models or network services."""
from copy import deepcopy
from decimal import localcontext
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest

from examples.link import trial
from servers import link_review, review_assets, runtime
from servers.storage import Project


class LinkReview(unittest.TestCase):
    def setUp(self):
        self.sources = trial.sample()

    def test_split_days_and_cost_effects_without_mutation(self):
        original = deepcopy(self.sources)
        with localcontext() as ctx:
            ctx.prec = 3
            result = link_review.evaluate(self.sources)
        self.assertEqual(original, self.sources)
        self.assertEqual(result["issues"], [])
        a, b = result["before"], result["after"]
        self.assertEqual([r["quantity"] for r in a["lines"] if r["item_code"] == "001"], ["3", "9"])
        self.assertEqual([r["quantity"] for r in b["lines"] if r["item_code"] == "001"], ["5.76", "8.64"])
        self.assertEqual(a["forecast"]["forecast_finish"], "2026-05-05")
        self.assertEqual(b["forecast"]["forecast_finish"], "2026-05-07")
        self.assertEqual(result["changes"]["finish_shift_calendar_days"], 2)
        self.assertEqual((a["total_vnd"], b["total_vnd"], result["delta_vnd"]),
                         ("25860000", "31025000", "5165000"))
        self.assertEqual(result["changes"]["effects"], dict(quantity_vnd="4080000", rate_vnd="720000",
                                                             scope_vnd="365000"))
        self.assertEqual([r["changes"] for r in result["changes"]["measurements"]],
                         [["quantity", "allocation"], ["rule", "quantity"], ["removed"], ["added"]])

    def test_independent_faults_do_not_yield_delta(self):
        expected = dict(codes={"WEIGHT_SUM", "WBS_MISMATCH", "UNKNOWN_ITEM"},
                        price={"PRICE_MISSING"}, reports={"PLANNING_FINISH_MISMATCH", "QS_AMOUNT"})
        for key, issues in expected.items():
            review = link_review.evaluate(trial.sample(key))
            self.assertTrue(issues <= {r["code"] for r in review["issues"]})
            self.assertTrue(review["before"]["complete"])
            self.assertIsNone(review["after"]["total_vnd"])
            self.assertFalse(review["complete"])
            self.assertIsNone(review["delta_vnd"])
            self.assertIsNone(review["changes"]["effects"])
            self.assertIsNone(review["changes"]["delta_vnd"])
            self.assertTrue(all("delta_vnd" not in item for item in review["changes"]["items"]))
            if key == "codes":
                self.assertEqual((review["unmatched"], review["ambiguous"]), (2, 1))
            elif key == "price":
                self.assertEqual(review["after"]["subtotal_vnd"], "12305000")

    def test_wrong_source_or_date_is_rejected_before_join(self):
        for path, value in [
            (("mapping", "scope"), "OTHER"), (("boq", "project"), "OTHER"),
            (("model", "after", "source"), "QTO-2"), (("mapping", "after", "boq_source"), "X"),
            (("schedule", "after", "revision"), "A"), (("mapping", "after", "model_revision"), "A"),
            (("mapping", "after", "schedule_revision"), "a"), (("boq", "after", "data_date"), "2026-04-29"),
            (("schedule", "before", "data_date"), "2026-04-30"), (("model", "before", "URL"), "X")
        ]:
            sources = deepcopy(self.sources)
            row = sources
            for key in path[:-1]:
                row = row[key]
            row[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                link_review.evaluate(sources)

    def test_same_keys_with_altered_semantics_hold_the_pair(self):
        schedule = self.sources["schedule"]["after"]
        schedule["calendar"]["holidays"].append("2026-05-15")
        schedule["activities"][0]["baseline_start"] = "2026-04-24"
        for row in (self.sources["boq"]["after"], self.sources["boq"]["after"]["qs_report"]):
            row.update(price_revision="P01", region="DIFFERENT")
        self.sources["model"]["after"]["measurements"][0]["element_id"] = "OTHER"
        result = link_review.evaluate(self.sources)
        expected = {"BASELINE_REUSED", "CALENDAR_REUSED", "PRICE_PERIOD_REUSED", "PRICE_REUSED",
                    "REGION_CHANGED", "MEASURE_REUSED"}
        self.assertEqual({r["code"] for r in result["issues"]}, expected)
        self.assertIsNone(result["delta_vnd"])
        self.assertTrue(result["before"]["complete"] and result["after"]["complete"])

    def test_same_element_and_basis_must_keep_measure_identifier(self):
        self.sources["model"]["after"]["measurements"][0]["measure_id"] = "NEW"
        for row in self.sources["mapping"]["after"]["allocations"][:2]:
            row["measure_id"] = "NEW"
        result = link_review.evaluate(self.sources)
        self.assertFalse(result["complete"])
        self.assertEqual(result["issues"][0]["code"], "MEASURE_REKEYED")

    def test_reordered_sources_do_not_change_decisions(self):
        expected = link_review.evaluate(self.sources)
        for stage in link_review.STAGES:
            for key, field in [("model", "measurements"), ("boq", "items"),
                               ("schedule", "activities"), ("mapping", "allocations")]:
                self.sources[key][stage][field].reverse()
        review = link_review.evaluate(self.sources)
        self.assertNotEqual(review.pop("fingerprints"), expected.pop("fingerprints"))
        self.assertEqual(review, expected)

    def test_raw_json_rejects_inconsistent_documents(self):
        for raw in (b'{"k":1,"k":2}', b'{"k":NaN}', b'{"k":1e1000}', b'{"k":"\\ud800"}',
                    b'[]', b'\xff', b'', b'['*1100+b']'*1100):
            with self.assertRaises(ValueError):
                review_assets.parse(raw)
        with self.assertRaises(ValueError):
            review_assets.parse(b'{"a":1}', 5)

    def test_project_artifact_and_evidence_are_private(self):
        with TemporaryDirectory() as root:
            ctx = Project(root)
            docs = trial.sample("codes")
            args = {k + "_id": ctx.put("json", row) for k, row in docs.items()}
            response = runtime.run(ctx, link_review.NAME, args)
            report = ctx.rows(response["report_id"])
            self.assertEqual(sum(row["outcome"] == "fail" for row in report), response["issues"] + 1)
            self.assertEqual(ctx.json(response["links_id"]), link_review.evaluate(docs))
            self.assertEqual([ctx.json(k) for k in args.values()], list(docs.values()))
            with self.assertRaises(ValueError):
                runtime.run(Project(root, project="other"), link_review.NAME, args)
            with self.assertRaises(ValueError):
                runtime.run(ctx, link_review.NAME, dict(args, mapping_id=args["model_id"]))
            with self.assertRaises(ValueError):
                runtime.run(ctx, link_review.NAME, dict(args, boq_id=ctx.put("csv", b"x,y")))

    def test_route_uses_only_registered_extracts(self):
        for phrase, expected in [("Đối soát WBS và BOQ hai lần sửa từ bản trích", "ready"),
                                 ("Kiểm bản trích 4D/5D", "ready"),
                                 ("Liên kết WBS BOQ, chưa có bản trích", "needs_input"),
                                 ("Kiểm 4D/5D bị từ chối quyền", "unavailable")]:
            reply = runtime.run(SimpleNamespace(mode="read_only"), "work_route", dict(
                statement=phrase, role_id="vn-planning-engineer", client_tools=["revit_get_current_target"]))
            self.assertEqual(reply["status"], expected)
            self.assertEqual(reply["tools"], [link_review.NAME, "read_report"] if expected == "ready" else [])
            self.assertEqual(reply["client_tools"], [])
        self.assertNotIn(link_review.NAME, runtime.registry("mock_mode"))
