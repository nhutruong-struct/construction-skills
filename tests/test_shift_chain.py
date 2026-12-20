from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.workbench import practice, replay, shift_chain as shift


class ShiftBriefing(unittest.TestCase):
    def test_reconcile_ticket_without_erasing_independent_work(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "shift"
            x = shift.run(out)
            self.assertEqual(len(x["roles"]), 10)
            self.assertEqual(len(list(out.glob("*.csv"))), 4)
            self.assertEqual([r["accepted_m2"]-r["prior_accepted_m2"] for r in x["work"]], [0, 1, 0])
            self.assertEqual([r["qa_recheck"] for r in x["work"]], [True, True, False])
            self.assertEqual([sum(r[k] for r in x["work"]) for k in
                              ("new_m2","rework_m2","documented_m2","accepted_m2","pending_m2")], [33,4,30,29,4])
            self.assertEqual(x["overlap"]["known_person_hours"], 2)
            self.assertEqual(sum(r["known_hours"] for r in x["labor"]), 10)
            self.assertEqual([r["meter_delta_h"] for r in x["equipment"]], [7, 5, 4])
            self.assertEqual({r["shift"] for r in x["equipment"]}, {"S1", "S2"})
            self.assertEqual(x["roles"]["R10"]["initial"]["traced_passes"], 4)
            self.assertEqual(x["roles"]["R10"]["corrected"]["traced_passes"], 5)

    def test_site_report_cannot_increase_certified_quantities_or_reuse_wrong_issue(self):
        case = practice.case("R02", "revised")
        diary = replay.invoke(case)
        changed = deepcopy(diary)
        changed["data"]["work"][0]["accepted"] += 1
        with self.assertRaisesRegex(ValueError, "SHIFT_CERTIFICATE"):
            shift.allocations(changed, case)
        received = shift.allocations(diary, case)
        received["allocations"][1]["certificate_issue"] = "A"
        out = replay.run_role("R17", **received)
        self.assertEqual(out["summary"]["held_m2"], 10)
        self.assertEqual(out["summary"]["accepted_m2"], 20)

    def test_no_workbook_library_and_no_overwriting(self):
        with TemporaryDirectory() as tmp, patch.dict("sys.modules", {"openpyxl": None}):
            out = Path(tmp) / "local"
            report = dict(synthetic=True, issued=False)
            tabs = dict(test=("Thử", "Mẫu", [{"id":"001", "ref":"=S1", "value": 8}]))
            replay.publish(out, report, tabs)
            self.assertEqual({f.name for f in out.iterdir()}, {"report.json", "test.csv"})
            self.assertIn("001,'=S1,8", (out/"test.csv").read_text("utf-8-sig"))
            with self.assertRaises(FileExistsError):
                replay.publish(out, report, tabs)
