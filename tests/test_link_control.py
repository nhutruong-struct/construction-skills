"""Cross-check both synthetic reports and reject plausible but wrong reviews."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from examples.link.control import audit
from servers.link_review import evaluate


ROOT = Path(__file__).resolve().parents[1] / "examples" / "link"


class LinkControl(unittest.TestCase):
    def setUp(self):
        self.sources = {key: json.loads((ROOT / f"{key}.json").read_text("utf-8"))
                        for key in ("model", "schedule", "mapping", "boq")}
        # A wire round trip breaks shared references before tampering.
        self.review = json.loads(json.dumps(evaluate(self.sources)))

    def test_dates_cover_holidays_progress_and_finish_to_start(self):
        original = deepcopy((self.sources, self.review))
        result = audit(self.sources, self.review)
        self.assertIs(result["matched"], True)
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(original, (self.sources, self.review))
        plans = result["planning"]
        self.assertEqual(plans["before"]["forecast_finish"], "2026-05-05")
        self.assertEqual([(r["forecast_start"], r["forecast_finish"], r["finish_variance_days"])
                          for r in plans["after"]["activities"]],
                         [("2026-04-27", "2026-04-29", 1), ("2026-05-04", "2026-05-04", 1),
                          ("2026-05-05", "2026-05-07", 2)])

    def test_costs_by_measure_activity_item_and_revision(self):
        result = audit(self.sources, self.review)
        a, b = result["qs"]["before"], result["qs"]["after"]
        self.assertEqual([(r["quantity"], r["unit"]) for r in a["lines"]],
                         [("3", "m3"), ("9", "m3"), ("60", "m2"), ("2", "ea")])
        self.assertEqual([r["quantity"] for r in b["lines"]], ["5.76", "8.64", "66", "8.5"])
        self.assertEqual([r["amount_vnd"] for r in b["items"]], ["18720000", "11880000", "425000"])
        self.assertEqual(a["by_activity_vnd"], dict(C1="3750000", C2="11250000", F="10860000"))
        self.assertEqual(b["by_activity_vnd"], dict(C1="7488000", C2="11232000", F="12305000"))
        self.assertEqual((a["total_vnd"], b["total_vnd"], result["delta_vnd"]),
                         ("25860000", "31025000", "5165000"))

    def test_reject_different_profile_even_if_review_passes(self):
        for key in ("project", "scope"):
            with self.subTest(key=key):
                sources = deepcopy(self.sources)
                for doc in sources.values():
                    doc[key] = "OTHER"
                review = evaluate(sources)
                self.assertTrue(review["complete"])
                with self.assertRaises(ValueError):
                    audit(sources, review)
        # An alternate fully allocated split leaves BOQ and grand totals intact.
        a, b = self.sources["mapping"]["before"]["allocations"][:2]
        a["weight"], b["weight"] = "0.50", "0.50"
        review = evaluate(self.sources)
        self.assertTrue(review["complete"])
        with self.assertRaises(ValueError):
            audit(self.sources, review)

    def test_source_or_reference_report_tampering(self):
        for mutate in (
            lambda s: s.pop("mapping"),
            lambda s: s["mapping"]["after"].update(schedule_revision="A"),
            lambda s: s["model"]["before"]["measurements"][0].update(unit="m2"),
            lambda s: s["schedule"]["after"]["calendar"]["holidays"].pop(),
            lambda s: s["schedule"]["before"]["activities"][1]["predecessors"].clear(),
            lambda s: s["schedule"]["after"]["planning_report"]["activities"][0].update(finish_variance_days=True),
            lambda s: s["boq"]["after"]["items"][1].update(unit_price_vnd="180001"),
            lambda s: s["boq"]["before"]["qs_report"]["items"].pop(),
            lambda s: s["boq"]["after"]["qs_report"].update(price_revision="P01"),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                sources = deepcopy(self.sources)
                mutate(sources)
                with self.assertRaises(ValueError):
                    audit(sources, self.review)

    def test_review_tampering_without_changing_original_data(self):
        for mutate in (
            lambda r: r.update(complete=1),
            lambda r: r["fingerprints"].pop("schedule"),
            lambda r: r["before"]["sources"]["model"].update(data_date="2026-04-28"),
            lambda r: r["after"]["forecast"]["activities"][0].update(forecast_finish="2026-05-01"),
            lambda r: r["after"]["forecast"]["lookahead"][1]["blockers"].clear(),
            lambda r: r["before"]["forecast"].update(late_count=False),
            lambda r: r["after"]["prices"].pop("price_source"),
            lambda r: r["before"]["lines"].pop(),
            lambda r: r["before"]["lines"][0].update(activity_id="C2"),
            lambda r: r["after"]["lines"][1].update(amount_vnd="11231999"),
            lambda r: r["after"]["items"][0].update(quantity="28.8"),
            lambda r: r["before"].update(subtotal_vnd=None),
            lambda r: r["changes"]["items"][0].update(rate_vnd="0"),
            lambda r: r["changes"]["effects"].update(quantity_vnd="4800000", rate_vnd="0"),
            lambda r: r["changes"]["measurements"].pop(),
            lambda r: r["changes"]["activities"][0].update(shift_calendar_days=1),
            lambda r: r.update(delta_vnd="0"),
        ):
            with self.subTest(line=mutate.__code__.co_firstlineno):
                review = deepcopy(self.review)
                mutate(review)
                with self.assertRaises(ValueError):
                    audit(self.sources, review)
