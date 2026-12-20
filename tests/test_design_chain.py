"""Independent assertions on the combined MEP/structures/print handover."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.workbench import design_chain as dc
from examples.workbench import practice, print_coordination as pc, proof
from examples.workbench.replay import invoke, table


class DesignHandover(unittest.TestCase):
    def test_read_back_prints_and_affected_lines(self):
        with TemporaryDirectory() as name:
            folder = Path(name) / "proofs"
            report = dc.run(folder)
            self.assertEqual(json.loads((folder / "report.json").read_bytes()), report)
            self.assertEqual([v["assigned_kn"] for v in report["loads"]], [10, 10, 13.2])
            self.assertEqual(report["supports_kn"], {"L11": 1.92, "L12": 1.28})
            self.assertEqual(sum(v["measured_lps"] for v in report["points"]), 200)
            self.assertEqual([v["delta_lps"] for v in report["points"]], [-6, 6])
            self.assertEqual(report["sheets"], {"S-01": ["V-01"], "S-02": ["V-02"]})
            self.assertEqual(len(report["unchanged"]), 8)
            self.assertEqual(report["split"], ["BCF-08"])
            self.assertEqual(report["first"]["held"], ["S-01", "S-02"])
            self.assertEqual(report["first"]["pending"][0]["reason"], "pdf_changed")
            self.assertEqual(report["corrected"]["held"], [])
            self.assertFalse(report["issued"])
            self.assertEqual(len(list(folder.glob("*.csv"))), 7)
            with (folder / "print_checks.csv").open(encoding="utf-8-sig", newline="") as stream:
                measured = list(csv.DictReader(stream))
            self.assertEqual(len(measured), 6)
            self.assertEqual([float(x["Đo (mm)"]) for x in measured], [57, 60, 60, 60, 60, 60])
            self.assertEqual([r["Chờ tờ"] for r in measured if r["Chờ tờ"]], ["S-01"])
            for row in measured:
                body = (folder / row["Tệp"]).read_bytes()
                self.assertEqual(sha256(body).hexdigest(), row["SHA-256"])
                self.assertAlmostEqual(dc.measure_segment(body, row["Tờ"], row["Khung nhìn"], row["Đoạn"]),
                                       float(row["Đo (mm)"]), places=4)
            if (folder / "review.xlsx").is_file():
                from openpyxl import load_workbook
                book = load_workbook(folder / "review.xlsx")
                try:
                    self.assertEqual([sheet.max_row - 4 for sheet in book], [6, 10, 8, 2, 3, 8, 1])
                    self.assertEqual(book["In thử"]["L6"].value, "S-01")
                    self.assertEqual(book["Tờ và khung nhìn"]["G7"].value, "Không")
                    self.assertEqual(book["Lưu lượng"]["F5"].value, -6)
                    self.assertEqual(book["Tải thiết bị"]["E6"].value, 3.2)
                    self.assertEqual(book["Chuyển phản lực"]["G5"].value, 15)
                finally:
                    book.close()
            self.assertEqual(report["missing"][0]["code"], "EQ-01/S-02/V-02")
            for exp in report["proposal"]:
                k = exp["sheet_id"]
                view = k.replace("S-", "V-")
                raw = [(folder / stage / exp["filename"]).read_bytes() for stage in ("first", "corrected")]
                lengths = [round(dc.measure_segment(doc, k, view, "CHK-01"), 3) for doc in raw]
                self.assertEqual(lengths, [57, 60] if k == "S-01" else [60, 60])
                self.assertEqual(raw[0] == raw[1], k != "S-01")
            with self.assertRaises(FileExistsError):
                dc.run(folder)

    def test_duplicate_and_changed_guid_hold_only_the_linked_view(self):
        case = practice.case("R29", "revised")
        sheets = invoke(case)["rows"]
        proofs = invoke(practice.case("R36", "revised"))["rows"]
        links = table(case, "relations")
        for data in (links + links[:1], [dict(links[0], guid="M-UNRELATED")] + links[1:]):
            self.assertEqual(dc.audit_mappings(sheets, proofs, data),
                             [dict(code="EQ-01/S-01/V-01", reason="view_mapping", recipient="R29")])

    def test_rejected_dimension_chain_cannot_reuse_old_receipt_or_preview(self):
        changed = pc.shop_job()
        segments = changed["assets"]["pc-dim"]["dimensions"][0]["segments"]
        segments[0]["actual"] += 2
        segments[1]["actual"] -= 2
        review = proof.invoke("shopdrawing_package_review", changed)
        self.assertEqual(review["summary"]["passing_totals_with_segment_failures"], 1)
        self.assertEqual(review["summary"]["failed_segments"], 2)
        with self.assertRaisesRegex(ValueError, "STALE_RECEIPT"):
            dc._receipt(practice.case("R36", "revised"), review)
        with self.assertRaisesRegex(ValueError, "CHECK_SHEET_S-01"):
            dc._batch(changed, review)
