from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
import unittest

from examples.workbench import ground_references as geo, room_openings, survey_chain as flow, survey_epochs
from examples.workbench.replay import run_role


class SurveyHandover(unittest.TestCase):
    def test_only_two_water_readings_one_point_and_one_sheet_change(self):
        with TemporaryDirectory() as root:
            out = Path(root)/"scope"
            x = flow.run(out)
            labels = " ".join(ElementTree.parse(out/"scope.svg").getroot().itertext())
            for key in ("BM1", "BB-P7", "BH01", "A-01", "T07"):
                self.assertIn(key, labels)
            self.assertEqual(len(list(out.glob("*.csv"))),5)
            self.assertEqual([r["ref"] for r in x["changes"] if r["difference_mm"]],
                             ["L1","P7","OBS-01","OBS-02"])
            self.assertEqual([r["after"] for r in x["changes"] if r["ref"] in ("L1","P7")], [12,11])
            self.assertEqual([r["after"] for r in x["changes"] if r["ref"].startswith("OBS")],
                             [98.81,98.71,98.6,99])
            self.assertEqual(x["impact"]["calculations"],["FND-01","FND-02"])
            self.assertEqual([s["sheet_id"] for s in x["shop"] if s["state"]=="hold"],["A-01"])
            self.assertEqual([s["state"] for s in x["revised"]],["ready_for_review"]*2)
            self.assertFalse(x["issued"])

    def test_receiver_rejects_stale_or_wrong_height_system(self):
        marks = run_role("R21", **survey_epochs.changed_benchmark()["R21"])["data"]["benchmarks"]
        for change in (dict(height_system="OTHER"), dict(revision="R01"), dict(elevation=100)):
            transferred = geo.changed_benchmark()
            transferred["benchmarks"][0].update(change)
            with self.assertRaisesRegex(ValueError, "DATUM_RECONCILIATION"):
                flow.water_transfer(marks,transferred)

    def test_wrong_view_cannot_be_used_for_architectural_sheet(self):
        data = room_openings.room_change()
        doors = run_role("R24",**data["R24"])
        cabinets = run_role("R25",**data["R25"])
        cabinets["rows"][0]["view_id"] = "AV-02"
        with self.assertRaisesRegex(ValueError, "ROOM_VIEW_TRACE"):
            flow.shop_check(doors,cabinets)
