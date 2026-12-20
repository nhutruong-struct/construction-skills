"""Cross the period boundary through Hub commands and reopen their saved evidence in RAM."""
from copy import deepcopy
import unittest

from examples.workbench import operations, pc, proof
from servers import pc_review


DAY = "2026-07-27"
FM = "fm_workorder_review"


def _week(*, include_history=False, mode=None):
    assets = pc.sources()
    scope = dict(pc.SCOPE, revision="R04", period_start=DAY, as_of=DAY)
    for asset in assets.values():
        asset["scope"] = scope.copy()
    for key, change in (("pc-plan", {"Planned": 130}), ("pc-diary", {"Ticket": "T27", "Gross": 100}),
                        ("pc-qa", {"Record": "BB27", "Accepted": 90})):
        table = assets[key]
        if mode is not None:
            table["history_mode"] = mode
        latest = dict(table["rows"][0], Day=DAY, **change)
        table["rows"] = (table["rows"] if include_history else []) + [latest]
    hours = assets["pc-hours"]
    hours["rows"] = [dict(hours["rows"][0], Day=DAY, AssignmentUID="A27", ActualHours=80)]
    shifts = assets["pc-options"]["calendar"]
    shifts.update(scope=scope.copy(), rows=shifts["rows"][1:])
    return assets


def _run(assets, through=pc_review.PROGRESS):
    packets = dict(assets)
    request = pc.requests()
    for index, (name, args) in enumerate(request.items()):
        inputs = {key: packets[key] for key in args.values()}
        result = proof.invoke(name, dict(args=args, assets=inputs, expect={}))
        if name == through:
            return result
        packets[request[pc_review.REPORT][pc_review.PREVIOUS[index]]] = result


def _orders():
    case = operations.fm_case()
    register = case["assets"][case["args"]["source_id"]]
    register["orders"][-1].update(date="2026-06-20", due_on="2026-06-30")
    return case, register


def _completion(register):
    order = register["orders"][-1]
    order.update(status="completed", revision="R03")
    fields = {k: order[k] for k in ("work_id", "asset_id", "serial", "space_name", "system_name")}
    proof_row = dict(register["evidence"][0], **fields, ref="BB-12", work_revision="R03", done_on="2026-07-02")
    register["evidence"].append(proof_row)
    return proof_row


class ProgressEvidence(unittest.TestCase):
    def test_first_week_legacy_and_declared_full(self):
        for mode in (None, "full"):
            assets = pc.sources()
            if mode:
                for key in ("pc-plan", "pc-diary", "pc-qa"):
                    assets[key]["history_mode"] = mode
            summary = _run(assets)["summary"]
            self.assertEqual((summary["actual"], summary["accepted"], summary["remaining"]), (600, 540, 400))

    def test_period_only_or_false_full_does_not_supply_an_opening_balance(self):
        for mode in (None, "period", "full"):
            with self.subTest(mode=mode):
                result = _run(_week(mode=mode), pc_review.REPORT)
                summary = result["summary"]
                self.assertEqual((summary["period_actual"], summary["period_accepted"]), (100, 90))
                self.assertEqual((summary["actual_hours"], summary["productivity"]), (80, 1.25))
                for metric in ("actual", "accepted", "rework", "actual_pct", "remaining", "pending", "required_hours"):
                    self.assertIsNone(summary[metric], metric)
                self.assertEqual(result["data"]["curve"], [])
                self.assertEqual(result["data"]["draft_changes"], [])
                self.assertTrue(all(r["forecast_finish"] is None for r in result["data"]["scenarios"]))
                gaps = [r for r in result["rows"] if r["rule"] == "history_gap"]
                self.assertEqual({r["packet_id"] for r in gaps}, {"pc-diary", "pc-qa", "pc-plan"})
                self.assertTrue(all(r["outcome"] == "unknown" and r["BOQ"] == "W01" for r in gaps))
                self.assertFalse(any(r["rule"] in ("progress_balance", "labor_balance") for r in result["rows"]))

    def test_resupply_history_once_and_keep_period_hours_separate(self):
        assets = _week(include_history=True, mode="full")
        assets["pc-diary"]["rows"].append(deepcopy(assets["pc-diary"]["rows"][0]))
        result = _run(assets, pc_review.REPORT)
        summary = result["summary"]
        self.assertEqual([summary[k] for k in ("actual", "accepted", "pending", "remaining")], [700, 630, 70, 300])
        self.assertEqual((summary["period_actual"], summary["required_hours"]), (100, 240))
        self.assertEqual(result["data"]["curve"][-1]["actual"], 700)
        self.assertTrue(any(r["rule"] == "duplicate" for r in result["rows"]))
        self.assertFalse(any(r["rule"] == "history_gap" for r in result["rows"]))

    def test_scope_is_per_table_and_never_guessed_from_a_misspelling(self):
        assets = _week(include_history=True, mode="full")
        assets["pc-qa"]["history_mode"] = "period"
        report = _run(assets, pc_review.REPORT)
        summary = report["summary"]
        self.assertEqual((summary["actual"], summary["remaining"], summary["period_accepted"]), (700, 300, 90))
        self.assertIsNone(summary["accepted"])
        self.assertIsNone(summary["pending"])
        self.assertFalse(any("accepted" in point for point in report["data"]["curve"]))
        assets["pc-diary"]["history_mode"] = "ful"
        with self.assertRaisesRegex(ValueError, "PC_BAD_HISTORY_MODE"):
            _run(assets)

    def test_saved_week_without_history_is_rechecked_against_schedule(self):
        # Reproduce a legacy packet that stated 100 cumulative and 900 remaining.
        assets = _week()
        replacement = deepcopy(assets)
        replacement["pc-tasks"]["rows"][0].update(ActualStart=DAY, BLStart=DAY, Start=DAY)
        old = _run(replacement)
        self.assertEqual(old["summary"]["remaining"], 900)
        schedule = _run(assets, pc_review.IMPORT)
        args = pc.requests()[pc_review.LABOR]
        inputs = {"pc-progress": old, "pc-schedule": schedule, "pc-resources": assets["pc-resources"],
                  "pc-hours": assets["pc-hours"]}
        labor = proof.invoke(pc_review.LABOR, dict(args=args, assets=inputs, expect={}))
        self.assertEqual(labor["summary"]["actual_hours"], 80)
        self.assertIsNone(labor["summary"]["required_hours"])
        self.assertTrue(any(r["rule"] == "progress_balance" for r in labor["rows"]))

    def test_missing_old_shifts_do_not_erase_today_or_an_independent_work_item(self):
        assets = _week(include_history=True, mode="full")
        assets["pc-diary"]["rows"] = assets["pc-diary"]["rows"][-1:]
        task = dict(assets["pc-tasks"]["rows"][0], TaskUID="002", BLStart=DAY, ActualStart=DAY, Start=DAY)
        assets["pc-tasks"]["rows"].append(task)
        for key, fields in (("pc-boq", dict(Approved=40)), ("pc-plan", dict(Planned=20)),
                            ("pc-diary", dict(Ticket="D2", Gross=20)), ("pc-qa", dict(Record="Q2", Accepted=15))):
            rows = assets[key]["rows"]
            rows.append(dict(rows[-1], TaskUID="002", BOQ="W02", **fields))
        doc = _run(assets)
        first, second = doc["data"]["lines"]
        self.assertEqual((first["actual"], first["period_actual"], first["accepted"]), (None, 100, 630))
        self.assertEqual((second["actual"], second["remaining"], second["pending"]), (20, 20, 5))
        self.assertNotIn("actual", doc["summary"])


class MaintenanceEvidence(unittest.TestCase):
    def test_prior_overdue_is_handed_over_outside_july_denominator(self):
        job, register = _orders()
        register["orders"].append(deepcopy(register["orders"][-1]))
        result = proof.invoke(FM, job)
        summary = result["summary"]
        self.assertEqual((summary["due"], summary["on_time"], summary["on_time_pct"]), (11, 9, 81.82))
        self.assertEqual((summary["open_overdue"], summary["carryover_overdue"]), (1, 1))
        self.assertEqual([(r["work_id"], r["state"]) for r in result["data"]["shift_handover"]],
                         [("WO-11", "overdue"), ("WO-12", "carryover_overdue")])

    def test_prior_completion_requires_matching_evidence_without_changing_july(self):
        job, register = _orders()
        evidence = _completion(register)
        evidence.update(work_revision="R02")
        doc = proof.invoke(FM, job)
        self.assertEqual(doc["data"]["register"][-1]["state"], "hold")
        self.assertEqual((doc["summary"]["held_orders"], doc["summary"]["on_time_pct"]), (1, 81.82))
        register["evidence"].pop()
        self.assertEqual(proof.invoke(FM, job)["data"]["register"][-1]["state"], "hold")

    def test_prior_completion_keeps_july_rate_and_only_the_other_open_order(self):
        job, register = _orders()
        _completion(register)
        doc = proof.invoke(FM, job)
        self.assertEqual(doc["data"]["register"][-1]["state"], "carryover_completed")
        self.assertEqual([r["work_id"] for r in doc["data"]["shift_handover"]], ["WO-11"])
        self.assertEqual([doc["summary"][k] for k in ("carryover_overdue", "due", "late", "on_time_pct")],
                         [0, 11, 1, 81.82])
        self.assertFalse(doc["data"]["closed_by_tool"])

    def test_meter_and_dated_orders_have_separate_denominators(self):
        job, register = _orders()
        meter_order = dict(register["orders"][-1], ref="WO-13", work_id="WO-13", unit="h", due_hours=500)
        del meter_order["due_on"]
        register["orders"].append(meter_order)
        register["readings"].append(dict(register["assets"][-1], ref="M-12", unit="h", hours=520))
        summary = proof.invoke(FM, job)["summary"]
        self.assertEqual([summary[k] for k in ("hourly_due", "open_overdue", "carryover_overdue", "shift_handover")],
                         [1, 1, 1, 3])
        self.assertEqual((summary["due"], summary["on_time_pct"]), (11, 81.82))
