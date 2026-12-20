"""Cross-check scheduling with CPM, simple exact examples and independent enumeration."""
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from random import Random
from statistics import NormalDist
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import options, pc
from servers import pc_review, schedule_analysis as analysis, tables
from servers.catalog import ROOT, load, validate_case
from servers.storage import Project


class Store:
    def __init__(self, assets):
        self.assets = assets
        self.rows = []

    def json(self, key):
        return self.assets[key]

    def report(self, rows):
        self.rows = list(rows)
        return "report-ID"

    def put(self, kind, value):
        assert kind == "json"
        self.assets["new-ID"] = json.loads(json.dumps(value, allow_nan=False))
        return "new-ID"


class Analysis(unittest.TestCase):
    def setUp(self):
        self.risk_args, self.risk_data = options.risk()
        self.model = self.risk_data["risk-w30"]
        self.opt_args, self.opt_data = options.leveling()
        self.config = self.opt_data["crew-w30"]
        self.acts = self.config["activities"]

    def risk(self, **overrides):
        return analysis.run(analysis.RISK, {**self.risk_args, **overrides}, Store(self.risk_data))

    def optimize(self, objective="finish"):
        ctx = Store(self.opt_data)
        result = analysis.run(analysis.OPTIMIZE, {**self.opt_args, "objective": objective}, ctx)
        scenario = ctx.json(result["scenario_id"])
        self.assertEqual(scenario["feasible"], result["feasible"])
        self.assertTrue(ctx.rows)
        return scenario

    def test_contracts(self):
        tools = {r["name"]: r for r in load(ROOT / "schemas/tools.json")}
        for name, case in options.cases().items():
            originals = deepcopy(case["assets"])
            ctx = Store(case["assets"])
            answer = analysis.run(name, case["args"], ctx)
            validate_case(dict(tool=name, input=case["args"], output=answer), tools)
            self.assertLessEqual(case["expect"].items(), answer.items())
            self.assertEqual({k: ctx.json(k) for k in originals}, originals)

    def test_import_to_risk_and_fixed_cpm(self):
        with TemporaryDirectory(prefix=".test-schedule-") as folder:
            ctx = Project(folder)
            ctx.put("json", dict(columns={}), "cols")
            ctx.put("csv", (ROOT/"templates/schedule.csv").read_bytes(), "activities")
            imported = tables.run("schedule_import", dict(source_id="activities", mapping_id="cols", format="csv"), ctx)
            schedule = imported["schedule_id"]
            ctx.put("json", options.CALENDAR, "cal-w30")
            cpm = tables.run("schedule_cpm", dict(schedule_id=schedule, calendar_id="cal-w30",
                                                 data_date="2026-07-27"), ctx)
            self.model.update(schedule_id=schedule, correlations=[], distributions={k: dict(kind="fixed") for k in "ABCD"})
            ctx.put("json", self.model, "risk-w30")
            ctx.put("json", {**self.risk_data["handover-b"], "schedule_id": schedule}, "handover-b")
            result = analysis.run(analysis.RISK, {**self.risk_args, "schedule_id": schedule}, ctx)
            self.assertEqual((result["p50"], result["p80"], result["late_trials"]), (cpm["finish"], cpm["finish"], 0))
            self.assertEqual(ctx.rows(result["report_id"])[0]["rule"], "risk")
            for key, asset in self.opt_data.items():
                ctx.put("json", asset, key)
            opt = analysis.run(analysis.OPTIMIZE, self.opt_args, ctx)
            self.assertEqual(ctx.json(opt["scenario_id"])["solution"]["cost_vnd"], 9300000)

    def test_known_seed_and_perfect_correlation(self):
        answer = self.risk()
        self.assertEqual(answer, self.risk())
        self.assertNotEqual(answer, self.risk(seed=43))
        # Perfect correlation makes C exactly 240 minutes shorter than B in every trial.
        normal, rng = NormalDist(), Random(42)
        draws = [rng.gauss(0, 1) for _ in range(2000)][::2]
        finish = sorted(1440 + int(961*normal.cdf(z)) for z in draws)
        self.assertEqual((finish[499], finish[799]), (1912, 2204))
        self.assertEqual(answer["late_trials"], sum(n > 1920 for n in finish))
        self.assertEqual(answer["p50"], "2026-07-30T15:52:00+07:00")
        self.assertEqual(answer["p80"], "2026-07-31T12:44:00+07:00")
        self.model["correlations"] = []
        self.assertNotEqual(answer, self.risk())
        self.model["correlations"] = [dict(a="C", b="B", rho=-1)]
        self.assertNotEqual(answer, self.risk())

    def test_milestone_and_holiday(self):
        self.risk_data["handover-b"]["activity_id"] = "A"
        self.risk_data["cal-w30"]["holidays"] = ["2026-07-27"]
        result = self.risk()
        self.assertEqual(result["p80"], "2026-07-28T16:00:00+07:00")
        self.assertEqual(result["late_trials"], 0)
        self.risk_data["handover-b"]["target"] = "2026-07-28T15:59:00+07:00"
        self.assertEqual(self.risk()["late_trials"], 1000)
        self.risk_data["handover-b"]["target"] = "2026-07-28T15:59:00"
        with self.assertRaisesRegex(ValueError, "TIMEZONE"):
            self.risk()

    def test_distribution_validation(self):
        self.model["distributions"]["B"] = dict(kind="triangular", low=480, high=1440, mode=960)
        answer = self.risk()
        self.assertLess(answer["p50"], answer["p80"])
        for wrong in (dict(kind="unknown"), dict(kind="uniform", low=1, high=1),
                      dict(kind="triangular", low=10, high=100, mode=200), dict(kind="fixed", override=0)):
            self.model["distributions"]["B"] = wrong
            with self.assertRaises(ValueError):
                self.risk()
        self.model["distributions"].pop("B")
        with self.assertRaisesRegex(ValueError, "DISTRIBUTION"):
            self.risk()

    def test_inconsistent_correlations(self):
        self.model["distributions"]["A"] = dict(kind="uniform", low=100, high=500)
        for wrong in (None, [dict(a="A", b="B", rho=2)], [dict(a="A", b="B", rho=float("nan"))],
                      [dict(a="D", b="B", rho=0)], [dict(a="A", b="B", rho=.3), dict(a="B", b="A", rho=.3)],
                      [dict(a="B", b="A", rho=1), dict(a="C", b="A", rho=1)],
                      [dict(a="B", b="A", rho=.95), dict(a="C", b="A", rho=-.95)]):
            self.model["correlations"] = wrong
            with self.assertRaises(ValueError):
                self.risk()
        del self.model["correlations"]
        with self.assertRaises(ValueError):
            self.risk()

    def test_bounds_source_and_dates(self):
        for overrides in (dict(trials=99), dict(trials=100001), dict(seed=-1), dict(seed=True)):
            with self.assertRaises(ValueError):
                self.risk(**overrides)
        for bad in (dict(schedule_id="other"), dict(as_of="2026-07-27"), dict(data_date="2026-07-26X")):
            self.risk_data["risk-w30"] = {**self.model, **bad}
            with self.assertRaises(ValueError):
                self.risk()
        self.risk_data["risk-w30"] = self.model
        self.risk_data["cal-w30"]["calendar_id"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "CALENDAR"):
            self.risk()

    def test_reject_cycles_and_unsupported_logic(self):
        rows = self.risk_data["net-w30"]["rows"]
        rows[0] = options.row("A", 480, "D")
        with self.assertRaisesRegex(ValueError, "CYCLIC"):
            self.risk()
        rows[0] = options.row("A", 480)
        rows[2]["relation"] = "SS"
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED"):
            self.risk()
        rows[2].update(relation="FS", constraint="Must finish on")
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED"):
            self.risk()

    def test_crew_transfer_and_float(self):
        result = self.optimize()
        self.assertEqual(result["status"], "optimal_on_grid")
        self.assertEqual(result["baseline_conflicts"], {"wall": "late"})
        self.assertEqual(result["baseline"]["activities"]["side"]["float_min"], 1920)
        tasks = result["solution"]["activities"]
        self.assertEqual((tasks["wall"]["end_slot"], tasks["side"]["start_slot"]), (4, 4))
        self.assertEqual(tasks["side"]["float_min"], 0)
        self.assertEqual(tasks["handover"]["start_slot"], 5)
        self.assertEqual(result["solution"]["peak"], 10)
        self.assertEqual(result["solution"]["cost_vnd"] - result["baseline"]["cost_vnd"], 800000)
        self.assertEqual(result, self.optimize())

    def test_infeasible_and_crew_locks(self):
        self.acts["side"]["due_slot"] = 4
        result = self.optimize()
        self.assertEqual(result["status"], "infeasible")
        self.assertFalse(result["feasible"])
        self.assertIsNone(result["solution"])
        self.acts["side"].update(due_slot=5, fixed_start_slot=0)
        self.assertEqual(self.optimize()["status"], "infeasible")
        self.acts["side"].update(fixed_start_slot=4)
        self.assertTrue(self.optimize()["feasible"])
        self.acts["side"].update(release_slot=5)
        self.assertFalse(self.optimize()["feasible"])

    def test_slot_capacities_and_skill(self):
        self.config["area_unavailable_slots"] = {"B": [1]}
        blocked = self.optimize()
        self.assertFalse(blocked["feasible"])
        self.assertIn("closed", blocked["rejections"]["wall"])
        self.config["area_unavailable_slots"] = {}
        for field, value in (("skills", ["side"]), ("unavailable_slots", [2])):
            crew = self.config["crews"]["N2"]
            old = crew[field]
            crew[field] = value
            self.assertFalse(self.optimize()["feasible"])
            crew[field] = old
        self.config["area_limits"]["B"] = 9
        self.assertFalse(self.optimize()["feasible"])
        self.config["area_limits"]["B"] = 10
        self.config["people_limit"] = 9
        self.assertFalse(self.optimize()["feasible"])

    def test_positive_lag_and_grid(self):
        self.opt_data["pkg-w30"]["rows"][-1]["lag_work_min"] = "480"
        self.assertFalse(self.optimize()["feasible"])
        self.opt_data["pkg-w30"]["rows"][-1]["lag_work_min"] = "30"
        with self.assertRaisesRegex(ValueError, "LAG_OFF_GRID"):
            self.optimize()
        self.config["slot_minutes"] = 70
        with self.assertRaisesRegex(ValueError, "SLOT_MUST_DIVIDE"):
            self.optimize()

    def test_limits_and_missing_costs(self):
        self.config["node_limit"] = 1
        self.assertEqual(self.optimize()["status"], "undetermined")
        self.config["node_limit"] = 10000
        self.acts["wall"]["modes"][1]["cost_vnd"] = None
        self.assertIsNone(self.optimize()["solution"]["cost_vnd"])
        with self.assertRaises(ValueError):
            self.optimize("cost")
        self.acts["side"]["modes"][0]["duration_work_min"] = 960
        with self.assertRaisesRegex(ValueError, "BASE_MODE"):
            self.optimize()

    def test_all_objectives_against_direct_enumeration(self):
        self.config.update(horizon_slots=6)
        for spec in self.acts.values():
            spec["due_slot"] = 6
        self.config["crews"]["N3"] = dict(people=2, skills=["side"], unavailable_slots=[])
        self.acts["side"]["modes"].append(dict(id="extra", crews=["N3"], duration_work_min=480, cost_vnd=1500000))
        # Independent enumeration of all wall starts, side starts, wall crew sizes and side crews.
        scores = []
        for start, side, fast, extra in product(range(3), range(6), range(2), range(2)):
            end = start + 5-fast
            overlap = start <= side < end
            if end > 6 or (overlap and fast and not extra):
                continue
            scores.append((max(end, side+1), 8500000+fast*800000+extra*1000000, 8+fast*2+overlap*2))
        for objective, order in (("finish", (0, 2)), ("cost", (1, 0, 2)), ("peak", (2, 0))):
            plan = self.optimize(objective)["solution"]
            observed = (plan["finish_slot"], plan["cost_vnd"], plan["peak"])
            self.assertEqual(tuple(observed[i] for i in order), min(tuple(s[i] for i in order) for s in scores))
        self.config["node_limit"] = 3
        limited = self.optimize()
        self.assertTrue(limited["feasible"])
        self.assertEqual(limited["status"], "unproven")

    def test_controls_bridge_is_separate(self):
        sample = pc.cases()[pc_review.REPORT]
        report = pc_review.review(pc_review.REPORT, sample["args"], Store(sample["assets"]))
        original = deepcopy(report)
        self.opt_args, self.opt_data = options.leveling("pc-result", report["data"]["scope"])
        self.opt_data["pc-result"] = report
        solution = self.optimize()["solution"]
        self.assertEqual(solution["activities"]["wall"]["end_slot"], 4)
        self.risk_data.update(self.opt_data)
        self.model.update(schedule_id="pkg-w30", correlations=[], distributions={
            key: dict(kind="fixed") for key in ("wall", "side", "handover")})
        self.risk_data["handover-b"].update(schedule_id="pkg-w30", activity_id="handover")
        self.assertEqual(self.risk(schedule_id="pkg-w30")["late_trials"], 1000)
        self.assertEqual(report, original)
        self.opt_data["crew-w30"]["crews"]["N2"]["people"] = 3
        with self.assertRaisesRegex(ValueError, "CREW_OR_BASE"):
            self.optimize()
        self.opt_data["cal-w30"]["minutes"] = 420
        with self.assertRaisesRegex(ValueError, "SHIFT_LENGTH"):
            self.optimize()
        report["data"]["scope"]["revision"] = "R04"
        with self.assertRaisesRegex(ValueError, "SCOPE"):
            self.optimize()


if __name__ == "__main__":
    unittest.main()
