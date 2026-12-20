"""Offline revision comparisons using synthetic revit_bbs_review results."""
from copy import deepcopy
from decimal import Decimal, localcontext
import json
import unittest

from examples.lots.bbs_delta import compare


def row(mark, grade, diameter, qty, unit, length, kg, cut):
    return dict(mark=mark, element_id=str(ord(mark)), host_id="10", host_mark="C01", level="L1",
                role="main", grade=grade, shape="00", diameter_mm=diameter, quantity=qty,
                unit_mm=unit, bends=0, hooks=0, profile="L" + unit, length_mm=length,
                mass_kg=kg, cut_mm=cut)


def group(grade, diameter, pieces, mm, kg):
    return dict(level="L1", host_mark="C01", grade=grade, diameter_mm=diameter, shape="00",
                pieces=pieces, length_mm=mm, mass_kg=kg)


def pattern(grade, diameter, marks, cuts, offcut):
    return dict(grade=grade, diameter_mm=diameter, marks=list(marks), cuts_mm=cuts,
                offcut_mm=offcut, loss_mm=2 * len(cuts))


def drafts():
    common = dict(document="TEST", status="review_required", write_allowed=False, optimal=True,
                  stock_mm=50, kerf_mm=2, laps=[dict(a="A", b="B", overlap_mm="1.5",
                                                    max_center_distance_mm="20")])
    old = dict(common, revision="A", baseline_revision=None, changes=[],
               rows=[row("A", "G1", "8", 2, "10.25", "20.5", "0.008", 11),
                     row("B", "G1", "8", 1, "19.5", "19.5", "0.008", 20),
                     row("C", "G1", "15.9", 1, "35.2", "35.2", "0.055", 36),
                     row("D", "G2", "8", 1, "12.75", "12.75", "0.005", 13)],
               groups=[group("G1", "8", 3, "40", "0.016"), group("G1", "15.9", 1, "35.2", "0.055"),
                       group("G2", "8", 1, "12.75", "0.005")],
               patterns=[pattern("G1", "8", "ABA", [11, 20, 11], 2),
                         pattern("G1", "15.9", "C", [36], 12), pattern("G2", "8", "D", [13], 35)],
               pieces=5, total_length_mm="87.95", total_mass_kg="0.076",
               stock_count=3, offcut_mm=49, loss_mm=10)
    new = dict(deepcopy(common), revision="B", baseline_revision="A",
               changes=[dict(mark=mark, change="unchanged" if mark == "D" else "changed",
                             delta_pieces=n, delta_mm=mm, delta_kg=kg)
                        for mark, n, mm, kg in (("A", 0, "0.5", "0"), ("B", 0, "6.25", "0.002"),
                                                ("C", 1, "5.05", "0.009"), ("D", 0, "0", "0"))],
               rows=[row("A", "G1", "8", 2, "10.5", "21", "0.008", 11),
                     row("B", "G1", "8", 1, "25.75", "25.75", "0.01", 26),
                     row("C", "G1", "16", 2, "20.125", "40.25", "0.064", 21),
                     row("D", "G2", "8", 1, "12.75", "12.75", "0.005", 13)],
               groups=[group("G1", "8", 3, "46.75", "0.018"), group("G1", "16", 2, "40.25", "0.064"),
                       group("G2", "8", 1, "12.75", "0.005")],
               patterns=[pattern("G1", "8", "AA", [11, 11], 24), pattern("G1", "8", "B", [26], 22),
                         pattern("G1", "16", "CC", [21, 21], 4), pattern("G2", "8", "D", [13], 35)],
               pieces=6, total_length_mm="99.75", total_mass_kg="0.087",
               stock_count=4, offcut_mm=85, loss_mm=12)
    return old, new


def delta(n, mm, kg, stock, offcut, loss):
    return dict(delta_pieces=n, delta_mm=mm, delta_kg=kg, delta_stock=stock,
                delta_offcut_mm=offcut, delta_loss_mm=loss)


class BbsDelta(unittest.TestCase):
    def test_split_changed_size_include_removed_added_and_unchanged(self):
        old, new = drafts()
        result = compare(old, new)
        self.assertEqual(result, dict(delta(1, "11.8", "0.011", 1, 36, 2), by_size=[
            dict(grade="G1", diameter_mm="8", **delta(0, "6.75", "0.002", 1, 44, 0)),
            dict(grade="G1", diameter_mm="15.9", **delta(-1, "-35.2", "-0.055", -1, -12, -2)),
            dict(grade="G1", diameter_mm="16", **delta(2, "40.25", "0.064", 1, 4, 4)),
            dict(grade="G2", diameter_mm="8", **delta(0, "0", "0", 0, 0, 0))]))
        self.assertEqual(result, json.loads(json.dumps(result)))
        for field in delta(0, "0", "0", 0, 0, 0):
            self.assertEqual(sum(Decimal(r[field]) for r in result["by_size"]), Decimal(result[field]))

    def test_order_independent_and_read_only(self):
        old, new = drafts()
        expected = compare(old, new)
        for field in ("rows", "groups", "patterns", "changes"):
            new[field].reverse()
        saved = deepcopy((old, new))
        self.assertEqual(compare(old, new), expected)
        self.assertEqual((old, new), saved)

    def test_decimal_precision_and_negative_totals(self):
        old, new = drafts()
        new["rows"][1].update(unit_mm="25.7500000000000001", length_mm="25.7500000000000001")
        new["groups"][0]["length_mm"] = "46.7500000000000001"
        new["total_length_mm"] = "99.7500000000000001"
        new["changes"][1]["delta_mm"] = "6.2500000000000001"
        with localcontext(prec=2):
            result = compare(new, dict(old, baseline_revision="B", revision="C"))
        result.pop("by_size")
        self.assertEqual(result, delta(-1, "-11.8000000000000001", "-0.011", -1, -36, -2))

    def test_reject_wrong_source_and_cut_settings(self):
        old, new = drafts()
        for change in (dict(document="OTHER"), dict(baseline_revision=None), dict(baseline_revision="X"),
                       dict(revision="A"), dict(stock_mm=51), dict(kerf_mm=1),
                       dict(status="approved"), dict(write_allowed=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(old, dict(new, **change))

    def test_matching_invalid_source_codes_do_not_establish_identity(self):
        old, new = drafts()
        for value in (None, True, 1, "", " A", "A\n", "Đ"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare(dict(old, document=value), dict(new, document=value))
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare(dict(old, revision=value), dict(new, baseline_revision=value))

    def test_check_each_total_in_both_revisions_even_if_errors_cancel(self):
        for field in ("pieces", "total_length_mm", "total_mass_kg", "stock_count", "offcut_mm", "loss_mm"):
            for indices in ((0,), (1,), (0, 1)):
                pair = drafts()
                for i in indices:
                    value = pair[i][field]
                    pair[i][field] = str(Decimal(value) + 1) if isinstance(value, str) else value + 1
                with self.subTest(field=field, indices=indices), self.assertRaisesRegex(ValueError, "TOTAL"):
                    compare(*pair)

    def test_check_group_totals_across_hosts(self):
        old, new = drafts()
        new["rows"][1].update(host_id="11", host_mark="C02")
        new["groups"][:1] = [group("G1", "8", 2, "21", "0.008"),
                             dict(group("G1", "8", 1, "25.75", "0.01"), host_mark="C02")]
        self.assertEqual(compare(old, new), compare(*drafts()))
        new["groups"][0]["mass_kg"], new["groups"][1]["mass_kg"] = "0.01", "0.008"
        with self.assertRaisesRegex(ValueError, "GROUP"):
            compare(old, new)

    def test_check_stock_allocation_even_when_header_totals_match(self):
        old, new = drafts()
        new["patterns"][0]["grade"] = "G2"
        with self.assertRaisesRegex(ValueError, "PATTERN"):
            compare(old, new)
        old, new = drafts()
        new["patterns"][0]["offcut_mm"] -= 1
        new["patterns"][1]["offcut_mm"] += 1
        with self.assertRaisesRegex(ValueError, "BALANCE"):
            compare(old, new)

    def test_reject_wrong_number_types_and_noncanonical_decimals(self):
        old, new = drafts()
        for change in (dict(kerf_mm=2.0), dict(pieces=6.0), dict(total_mass_kg="0.0870"),
                       dict(total_mass_kg=0.087), dict(total_length_mm="9975e-2"), dict(stock_count=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(old, dict(new, **change))


if __name__ == "__main__":
    unittest.main()
