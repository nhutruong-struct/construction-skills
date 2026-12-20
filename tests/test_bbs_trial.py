"""Offline acceptance of Revit BBS captures, the review tool, and exported files."""
from base64 import b64decode
from collections import Counter
from copy import deepcopy
from csv import DictReader
from decimal import Decimal
from importlib.util import find_spec
from io import BytesIO, StringIO
from math import cos, radians, sin
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from examples.lots import bbs_trial
from servers.catalog import ROOT, load
from servers.revit_bbs_review import NAME
from servers.runtime import run


class BbsTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = bbs_trial.cases()
        cls.public = bbs_trial.public_bbs()

    def setUp(self):
        self.args = deepcopy(self.cases["B"]["input"])

    def review(self, args):
        return run(SimpleNamespace(mode="read_only"), NAME, args)

    def bar(self, mark):
        return next(row for row in self.args["bars"] if row["mark"] == mark)

    def reject(self, code):
        with self.assertRaisesRegex(ValueError, code):
            self.review(self.args)

    def test_published_revisions_replay_through_read_only_runtime(self):
        self.assertEqual(set(self.cases), {"A", "B"})
        self.assertEqual(set(self.public["revisions"]), {"A", "B"})
        example = load(ROOT / "skills/rebar-bbs/examples/case.json")
        self.assertEqual(example, self.cases["B"])
        self.assertEqual(self.review(example["input"]), example["output"])
        for revision, case in self.cases.items():
            with self.subTest(revision=revision):
                self.assertEqual(case, self.public["revisions"][revision]["case"])
                self.assertEqual(case["tool"], NAME)
                output = self.review(case["input"])
                self.assertEqual(output, case["output"])
                self.assertEqual(output["status"], "review_required")
                self.assertIs(output["write_allowed"], False)

    def test_saved_readback_evidence(self):
        evidence = self.public["evidence"]
        self.assertTrue(evidence["active_unchanged"])
        self.assertEqual(evidence["after"], dict(unchanged=True, others=0, rebars=0, columns=0))
        self.assertNotEqual(evidence["files"]["A"]["sha256"], evidence["files"]["B"]["sha256"])
        for rev, source in evidence["files"].items():
            with self.subTest(revision=rev):
                self.assertTrue(source["matches_before_save"])
                readback = source["readback"]
                self.assertTrue(readback["unchanged"])
                self.assertEqual((readback["opening"], readback["total"]), (f"BBS-{rev}", 7))
                expected = {item["mark"]: (item["q"], str(item["curveSum"]))
                            for item in readback["capture"]}
                self.assertEqual({r["mark"]: (r["quantity"], r["length_mm"])
                                  for r in self.cases[rev]["output"]["rows"]}, expected)

    def test_measured_quantities_and_mass_for_both_revisions(self):
        expected = {"A": (11, "31285.683775", "32.813"), "B": (13, "36271.947029", "35.738")}
        for rev, case in self.cases.items():
            with self.subTest(revision=rev):
                out = case["output"]
                self.assertEqual(len(out["rows"]), 7)
                self.assertEqual((out["pieces"], out["total_length_mm"], out["total_mass_kg"]), expected[rev])
                self.assertEqual(sum(Decimal(row["mass_kg"]) for row in out["rows"]),
                                 Decimal(expected[rev][2]))

    def test_changed_marks_survive_reordered_ids_and_rows(self):
        old = self.cases["A"]["output"]
        new = self.cases["B"]["output"]
        old_ids = {r["mark"]: r["element_id"] for r in old["rows"]}
        new_ids = {r["mark"]: r["element_id"] for r in new["rows"]}
        self.assertNotEqual(old_ids["T02"], new_ids["T02"])
        self.assertEqual(set(old_ids.values()), set(new_ids.values()))
        self.args["bars"].reverse()
        self.args["baseline"].reverse()
        actual = self.review(self.args)
        self.assertEqual(actual["changes"], new["changes"])
        self.assertEqual([r for r in actual["changes"] if r["change"] != "unchanged"], [
            dict(mark="D01", change="changed", delta_pieces=2, delta_mm="4836.263254", delta_kg="2.691"),
            dict(mark="T01", change="changed", delta_pieces=0, delta_mm="150", delta_kg="0.234"),
        ])
        self.assertEqual(self.public["delta"]["delta_kg"], "2.925")

    def test_rotated_tangent_laps_replay_through_runtime(self):
        for angle in (12.5, 30, 45, 77):
            args = deepcopy(self.args)
            c, s = cos(radians(angle)), sin(radians(angle))
            for bar in args["bars"]:
                if bar["mark"] not in ("T01", "T02"):
                    continue
                line = bar["segments"][0]
                offset = 0 if bar["mark"] == "T01" else float(bar["diameter_mm"])
                for key in ("a", "mid", "b"):
                    _, y, z = line[key]
                    line[key] = [round(z*s + offset*c, 6), y, round(z*c - offset*s, 6)]
            with self.subTest(angle=angle):
                result = self.review(args)
                lap, = result["laps"]
                self.assertAlmostEqual(float(lap.pop("measured_center_distance_mm")), 15.9, delta=0.000002)
                self.assertEqual(lap, dict(a="T01", b="T02", overlap_mm="550", max_center_distance_mm="51"))
                self.assertEqual(result["total_mass_kg"], "35.738")

    def test_declared_lap_already_in_developed_lengths(self):
        for rev, overlap in (("A", "400"), ("B", "550")):
            with self.subTest(revision=rev):
                args, out = (self.cases[rev][key] for key in ("input", "output"))
                self.assertEqual(out["laps"], [dict(a="T01", b="T02", overlap_mm=overlap,
                                                    max_center_distance_mm="51", measured_center_distance_mm="51")])
                without_lap = self.review(dict(args, laps=[]))
                self.assertEqual(without_lap, dict(out, laps=[]))
        self.args["laps"][0]["overlap_mm"] = "400"
        self.reject("BBS_LAP_LENGTH_MISMATCH")

    def test_declared_center_limit_rejects_parallel_bars_ten_metres_apart(self):
        first, second = (self.bar(mark)["segments"][0] for mark in ("T01", "T02"))
        for key in ("a", "mid", "b"):
            second[key][0] = first[key][0] + 10_000
        self.reject("BBS_LAP_CENTER_DISTANCE_EXCEEDED")

    def test_kilometre_spacing_is_visible_next_to_oversized_limit(self):
        first, second = (self.bar(mark)["segments"][0] for mark in ("T01", "T02"))
        for key in ("a", "mid", "b"):
            second[key][0] = first[key][0] + 1_000_000
        self.args["laps"][0]["max_center_distance_mm"] = "2000000"
        lap, = self.review(self.args)["laps"]
        self.assertEqual(lap, dict(self.args["laps"][0], measured_center_distance_mm="1000000"))
        self.args["laps"][0] = lap
        self.reject("INVALID_INPUT")

    def test_centrelines_and_revit_rounding_per_piece(self):
        for rev, qty, revit_mm, diff in (("A", 5, "12100", "9.341865"), ("B", 7, "16940", "13.078611")):
            with self.subTest(revision=rev):
                case = self.cases[rev]
                tie = next(r for r in case["input"]["bars"] if r["mark"] == "D01")
                row = next(r for r in case["output"]["rows"] if r["mark"] == "D01")
                reconciliation = next(r for r in case["output"]["reconciliation"] if r["mark"] == "D01")
                length = sum(Decimal(s["length_mm"]) for s in tie["segments"])
                self.assertEqual(length, Decimal("2418.131627"))
                self.assertEqual((row["bends"], row["hooks"], row["quantity"], row["cut_mm"]), (5, 2, qty, 2419))
                self.assertEqual(Decimal(row["length_mm"]), length * qty)
                self.assertEqual(reconciliation, dict(mark="D01", rounding_mm="10",
                                                      revit_total_mm=revit_mm, difference_mm=diff))
                self.assertEqual(Decimal(revit_mm), 2420 * qty)

    def test_stock_balance_separates_kerf_and_offcut(self):
        for rev, loss, offcut in (("A", 33, 27176), ("B", 39, 22182)):
            with self.subTest(revision=rev):
                out = self.cases[rev]["output"]
                self.assertEqual((out["stock_count"], out["loss_mm"], out["offcut_mm"]), (5, loss, offcut))
                self.assertIs(out["optimal"], True)
                self.assertEqual(out["pieces"] * out["kerf_mm"], loss)
                rows = {row["mark"]: row for row in out["rows"]}
                pieces = Counter()
                for pattern in out["patterns"]:
                    self.assertEqual(sum(pattern["cuts_mm"]) + pattern["loss_mm"] + pattern["offcut_mm"], 11700)
                    for mark, cut in zip(pattern["marks"], pattern["cuts_mm"], strict=True):
                        row = rows[mark]
                        self.assertEqual((pattern["grade"], pattern["diameter_mm"], cut),
                                         (row["grade"], row["diameter_mm"], row["cut_mm"]))
                        pieces[mark] += 1
                self.assertEqual(pieces, {mark: row["quantity"] for mark, row in rows.items()})
                cut_total = sum(row["quantity"] * row["cut_mm"] for row in rows.values())
                self.assertEqual(cut_total + loss + offcut, 5 * 11700)

    def test_reject_invalid_set_positions(self):
        for problem in ("missing", "repeated", "moved origin"):
            with self.subTest(problem=problem):
                self.args = deepcopy(self.cases["B"]["input"])
                offsets = self.bar("D01")["offsets_mm"]
                if problem == "missing":
                    offsets.pop()
                elif problem == "repeated":
                    offsets[-1] = offsets[-2]
                else:
                    offsets[0] = [0, 0, -1]
                self.reject("BBS_SET_POSITIONS")

    def test_reject_shared_hook_id_with_different_angles(self):
        tie, main = self.bar("D01"), self.bar("M01")
        self.assertNotEqual(tie["hook_angles_deg"], main["hook_angles_deg"])
        main["hook_ids"] = tie["hook_ids"].copy()
        self.reject("BBS_HOOK_TYPE_ANGLE")

    def test_reject_baseline_host_mark_conflict(self):
        left, right = self.args["baseline"][:2]
        self.assertEqual((left["host_mark"], left["host_id"]), (right["host_mark"], right["host_id"]))
        right["host_id"] = "9999999"
        self.reject("BBS_BASELINE_HOST")

    def test_reject_revit_total_rounded_after_multiplying(self):
        self.bar("D01")["revit_total_mm"] = "16930"
        self.reject("BBS_REVIT_TOTAL_MISMATCH")

    def test_reject_missing_or_changed_centreline(self):
        for key, value, error in (("segments", [], "INVALID_INPUT"),
                                  ("segments", self.bar("D01")["segments"][1:], "BBS_HOOK_PATH"),
                                  ("hook_angles_deg", [90, 90], "BBS_HOOK_ANGLE")):
            with self.subTest(key=key, error=error):
                self.args = deepcopy(self.cases["B"]["input"])
                self.bar("D01")[key] = value
                self.reject(error)

    def test_publication_rejects_missing_or_changed_workbook(self):
        with patch.object(bbs_trial, "REPORTS", ROOT / "skills/rebar-bbs/examples"):
            with self.assertRaises(FileNotFoundError):
                bbs_trial.public_bbs()

        original = Path.read_bytes

        def changed(path):
            data = original(path)
            return data + b"tampered" if path == bbs_trial.REPORTS / "bbs-B.xlsx" else data

        with patch.object(Path, "read_bytes", changed):
            with self.assertRaisesRegex(ValueError, "STALE_BBS_REPORT"):
                bbs_trial.public_bbs()

    def test_public_csv_round_trip(self):
        for rev, entry in self.public["revisions"].items():
            with self.subTest(revision=rev):
                self.assertTrue(entry["csv"].startswith("\ufeff"))
                records = list(DictReader(StringIO(entry["csv"].removeprefix("\ufeff"), newline="")))
                out = entry["case"]["output"]
                self.assertEqual(len(records), 7)
                for actual, expected in zip(records, out["rows"], strict=True):
                    source = dict(document=out["document"], revision=rev, status="review_required",
                                  write_allowed="false")
                    self.assertEqual(actual, dict(source, **{key: str(val) for key, val in expected.items()}))

    @unittest.skipUnless(find_spec("openpyxl"), "Requires the Excel extra")
    def test_public_workbooks_round_trip_all_sheets_and_charts(self):
        from openpyxl import load_workbook
        from openpyxl.chart import ScatterChart

        for rev, entry in self.public["revisions"].items():
            with self.subTest(revision=rev):
                out = entry["case"]["output"]
                with BytesIO(b64decode(entry["data"], validate=True)) as data:
                    book = load_workbook(data)
                self.assertEqual(book.sheetnames, ["Tổng hợp", "BBS", "Theo nhóm", "Thay đổi", "Nối chồng",
                                                   "Phương án cắt", "Đối chiếu Revit", "Sơ đồ thanh"])
                self.assertEqual(book["Tổng hợp"]["C9"].value, float(out["total_mass_kg"]))
                self.assertEqual(book["Tổng hợp"].page_setup.fitToHeight, 1)
                self.assertTrue(all(sheet.print_area for sheet in book))
                self.assertEqual([b.id for b in book["Sơ đồ thanh"].row_breaks.brk], [14, 24, 34])
                self.assertEqual(book["BBS"]["Q9"].value, out["rows"][0]["element_id"])
                self.assertEqual(book["Theo nhóm"][f"G{book['Theo nhóm'].max_row}"].value, out["pieces"])
                self.assertEqual(book["Thay đổi"]["B9"].value, "D01" if rev == "B" else None)
                self.assertEqual(book["Nối chồng"]["F9"].value, int(out["laps"][0]["overlap_mm"]))
                self.assertEqual(book["Nối chồng"]["G9"].value, 51)
                self.assertEqual(book["Nối chồng"]["H9"].value, 51)
                cut = book["Phương án cắt"]
                self.assertEqual((cut[f"I{cut.max_row}"].value, cut[f"J{cut.max_row}"].value),
                                 (out["loss_mm"], out["offcut_mm"]))
                self.assertEqual(book["Đối chiếu Revit"]["E9"].value, int(out["reconciliation"][0]["revit_total_mm"]))
                diagram = book["Sơ đồ thanh"]
                self.assertEqual(len(diagram._charts), 7)
                self.assertEqual(set(entry["drawings"]), {row["mark"] for row in out["rows"]})
                for i, (row, chart) in enumerate(zip(out["rows"], diagram._charts, strict=True)):
                    self.assertIsInstance(chart, ScatterChart)
                    self.assertIn(f"Mark {row['mark']} ", diagram[f"B{5 + 5 * i}"].value)
                    self.assertEqual(diagram[f"D{8 + 5 * i}"].value, row["profile"])
                    drawing = entry["drawings"][row["mark"]]
                    path = drawing["path"].split()
                    self.assertEqual(path.count("M"), 1)
                    self.assertEqual(path.count("A"), row["bends"])
                    stroke = chart.series[0]
                    xs, ys = stroke.xVal.numLit.pt, stroke.yVal.numLit.pt
                    self.assertGreaterEqual(len(xs), 2)
                    self.assertEqual(len(xs), len(ys))
                    for point, xy in ((0, path[1:3]), (-1, path[-2:])):
                        x, y = map(float, xy)
                        self.assertAlmostEqual(xs[point].v, x)
                        self.assertAlmostEqual(ys[point].v, 240 - y)
                    labels = [series.title.v for series in chart.series if series.title]
                    self.assertEqual(labels, [label["text"] for label in drawing["labels"]])
                self.assertFalse(any(c.data_type == "f" for sheet in book for cells in sheet for c in cells))
