from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import asset_requirements as assets, delivery_chain as chain, permit_operations as fm
from examples.workbench import practice
from examples.workbench.replay import one, run_role, table


class DeliveryHandover(unittest.TestCase):
    def test_receipts_and_file_contents_are_independent(self):
        with TemporaryDirectory() as dirname:
            out = Path(dirname)/"delivery"
            report = chain.run(out)
            self.assertEqual(len(list(out.glob("*.csv"))), 6)
            for idx, version in ((0,"V02"),(2,"V03")):
                body = (out/version/"P01.ifc").read_bytes()
                self.assertEqual(sha256(body).hexdigest(),report["files"][idx]["sha256"])
            self.assertNotEqual(report["files"][0]["sha256"],report["files"][2]["sha256"])
            self.assertFalse(report["files"][1]["verified"])
            self.assertEqual(report["reopen"],["P04","P05"])
            self.assertEqual([d["coverage_percent"] for d in report["coverage"]],[94,96])
            self.assertEqual([d["meets_threshold"] for d in report["coverage"]],[False,True])
            self.assertEqual(report["coverage"][1]["missing"],["EQ-49","EQ-50"])
            self.assertEqual([d["permit"] for d in report["permits"]],[None,"BN-02"])
            self.assertEqual([d["bim"] for d in report["permits"]],["RC-P01-V03"]*2)
            self.assertEqual(report["on_hold"]["register_room"], "P101")
            self.assertEqual(report["on_hold"]["handover_room"], "P201")
            self.assertEqual(report["handover"][-1]["orders"],["WO-11"])
            self.assertEqual([d["percent"] for d in report["handover"]],[81.82]*3)

    def test_old_bytes_and_unmatched_serial_hold_the_transfer(self):
        validated = run_role("R31")
        with self.assertRaisesRegex(ValueError, "FILE_REVIEW_REQUIRED"):
            chain.verified(validated,b"stale byte stream")
        source = one(table(practice.case("R31","revised"),"files"),package="P01",version="V03")
        src = fm.moved_equipment()
        src["assets"][0]["serial"] = "OTHER"
        coverage = chain.coverage(assets.asset_change()["after"])
        with self.assertRaisesRegex(ValueError,"ASSET_MAP_EQ-01"):
            chain.operations(validated,coverage,src,b64decode(source["content_base64"]))

    def test_wrong_drawing_revision_cannot_close_round(self):
        link = run_role("R31")["data"]["sheet_links"][0]
        with self.assertRaisesRegex(ValueError,"PERMIT_SHEET"):
            chain.permit(dict(link,sheet_revision="R03"),received=True)
