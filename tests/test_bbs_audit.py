"""Synthetic result only, independent of the BBS implementation and model files."""
from copy import deepcopy
from decimal import localcontext
import unittest

from examples.lots.bbs_audit import verify


def sample():
    first = dict(level="L1", host_mark="H1", grade="G1", diameter_mm="16", shape="S")
    second = dict(level="L2", host_mark="H2", grade="G2", diameter_mm="15.9", shape="U")
    straight = dict(first, host_id="10", role="main", bends=0, hooks=0, profile="L")
    return dict(
        document="TEST", revision="A", baseline_revision=None, changes=[],
        status="review_required", write_allowed=False,
        rows=[
            dict(straight, mark="A", element_id="11", quantity=2, unit_mm="1000.1",
                 length_mm="2000.2", mass_kg="3.157", cut_mm=1001),
            dict(straight, mark="B", element_id="12", quantity=1, unit_mm="1000.1",
                 length_mm="1000.1", mass_kg="1.578", cut_mm=1001),
            dict(straight, mark="C", element_id="13", quantity=1, unit_mm="1000",
                 length_mm="1000", mass_kg="1.578", cut_mm=1000),
            dict(second, mark="D", element_id="21", host_id="20", role="stirrup", bends=2,
                 hooks=2, profile="L-A-L-A-L", quantity=2, unit_mm="1024.003",
                 length_mm="2048.006", mass_kg="3.192", cut_mm=1025),
        ],
        groups=[dict(first, pieces=4, length_mm="4000.3", mass_kg="6.313"),
                dict(second, pieces=2, length_mm="2048.006", mass_kg="3.192")],
        pieces=6, total_length_mm="6048.306", total_mass_kg="9.505",
        laps=[dict(a="B", b="C", overlap_mm="100.25", max_center_distance_mm="16",
                   measured_center_distance_mm="16")],
        stock_mm=3009, kerf_mm=2, stock_count=3, loss_mm=12, offcut_mm=2962, optimal=True,
        patterns=[
            dict(grade="G1", diameter_mm="16", marks=["A", "B", "A"], cuts_mm=[1001, 1001, 1001],
                 loss_mm=6, offcut_mm=0),
            dict(grade="G1", diameter_mm="16", marks=["C"], cuts_mm=[1000], loss_mm=2, offcut_mm=2007),
            dict(grade="G2", diameter_mm="15.9", marks=["D", "D"], cuts_mm=[1025, 1025],
                 loss_mm=4, offcut_mm=955),
        ],
    )


class BbsAudit(unittest.TestCase):
    def test_exact_read_only_and_order_independent(self):
        data = sample()
        for field in ("groups", "patterns", "rows"):
            data[field].reverse()
        original = deepcopy(data)
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertIs(verify(data), True)
        self.assertEqual(data, original)

    def test_round_after_quantity_before_grouping(self):
        # Rounding A's pieces separately gives 3.156. Rounding all G1 together gives 6.314.
        for row_mass, group_mass, total in (("3.156", "6.312", "9.504"), ("3.157", "6.314", "9.506")):
            data = sample()
            data["rows"][0]["mass_kg"] = row_mass
            data["groups"][0]["mass_kg"] = group_mass
            data["total_mass_kg"] = total
            with self.subTest(total=total), self.assertRaises(ValueError):
                verify(data)

    def test_recompute_each_length_and_ignore_lap_in_totals(self):
        data = sample()
        data["rows"][0]["length_mm"] = "2000.3"
        data["rows"][1]["length_mm"] = "1000"
        with self.assertRaises(ValueError):
            verify(data)
        with self.assertRaises(ValueError):
            verify(dict(sample(), total_length_mm="6148.556"))

    def test_totals_and_review_flags(self):
        for field, bad in dict(pieces=5, total_length_mm="6048.307", total_mass_kg="9.506",
                               stock_count=4, offcut_mm=2961, loss_mm=10, status="approved",
                               write_allowed=0, optimal=1).items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(dict(sample(), **{field: bad}))

    def test_each_group_key_and_subtotal(self):
        for field, bad in dict(level="L3", host_mark="H2", grade="G2", diameter_mm="15.9",
                               shape="U", length_mm="4000.2", mass_kg="6.314", pieces=3).items():
            data = sample()
            data["groups"][0][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(data)

    def test_missing_or_repeated_group(self):
        a, b = sample()["groups"]
        for groups in ([a], [a, a, b], [a, a]):
            with self.assertRaises(ValueError):
                verify(dict(sample(), groups=groups))

    def test_mark_element_and_canonical_measurements(self):
        for field, bad in (("mark", "B"), ("mark", "Đ"), ("element_id", "12"), ("host_id", "011"),
                           ("element_id", 11), ("unit_mm", "1000.10"), ("unit_mm", "1.0001e3"),
                           ("length_mm", 2000.2), ("mass_kg", "03.157"), ("mass_kg", "NaN"),
                           ("quantity", 2.0), ("bends", False), ("hooks", -1), ("role", "other")):
            data = sample()
            data["rows"][0][field] = bad
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                verify(data)

    def test_cut_length_rounded_up_even_if_balance_matches(self):
        data = sample()
        data["rows"][3]["cut_mm"] = 1024
        data["patterns"][2].update(cuts_mm=[1024, 1024], offcut_mm=957)
        data["offcut_mm"] += 2
        with self.assertRaises(ValueError):
            verify(data)

    def test_pairing_even_if_counts_and_stock_totals_match(self):
        data = sample()
        data["patterns"][0]["marks"][1] = "A"  # Same cut length as B.
        with self.assertRaises(ValueError):
            verify(data)
        data["patterns"][0]["marks"][1] = "C"
        data["patterns"][1]["marks"][0] = "B"  # Right quantities, switched lengths.
        with self.assertRaises(ValueError):
            verify(data)

    def test_patterns_must_cover_all_pieces(self):
        data = sample()
        data["patterns"].pop()
        data.update(stock_count=2, loss_mm=8, offcut_mm=2007)
        with self.assertRaises(ValueError):
            verify(data)

    def test_pattern_array_and_material(self):
        for field, bad in (("marks", ["C", "A"]), ("cuts_mm", [1000, 1]), ("cuts_mm", [1000.0]),
                           ("marks", ["X"]), ("grade", "G2"), ("diameter_mm", "15.9")):
            data = sample()
            data["patterns"][1][field] = bad
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify(data)

    def test_stock_balance_per_bar(self):
        data = sample()
        data["patterns"][1]["offcut_mm"] -= 1
        data["patterns"][2]["offcut_mm"] += 1
        with self.assertRaises(ValueError):
            verify(data)

    def test_charge_last_kerf_and_accept_zero_kerf(self):
        data = sample()
        data["patterns"][1].update(loss_mm=0, offcut_mm=2009)
        data.update(loss_mm=10, offcut_mm=2964)
        with self.assertRaises(ValueError):
            verify(data)
        for pattern in data["patterns"]:
            pattern["offcut_mm"] += pattern["loss_mm"]
            pattern["loss_mm"] = 0
        data.update(kerf_mm=0, loss_mm=0, offcut_mm=2974)
        self.assertIs(verify(data), True)

    def test_lap_pair_and_extent(self):
        for a, b, mm in (("B", "X", "1"), ("C", "C", "1"), ("C", "D", "1"), ("B", "C", "0"),
                         ("B", "C", "1000.01"), ("B", "C", "1.0")):
            with self.subTest(a=a, b=b, mm=mm), self.assertRaises(ValueError):
                verify(dict(sample(), laps=[dict(a=a, b=b, overlap_mm=mm, max_center_distance_mm="16",
                                                measured_center_distance_mm="16")]))
        for measured in ("15.99", "16.000003"):
            data = sample()
            data["laps"][0]["measured_center_distance_mm"] = measured
            with self.assertRaisesRegex(ValueError, "lap center distance limit"):
                verify(data)

    def test_changes_and_signed_deltas(self):
        changes = [dict(mark="A", change="added", delta_pieces=2, delta_mm="2000.2", delta_kg="3.157"),
                   dict(mark="B", change="unchanged", delta_pieces=0, delta_mm="0", delta_kg="0"),
                   dict(mark="C", change="changed", delta_pieces=-1, delta_mm="-1000", delta_kg="-1.579"),
                   dict(mark="D", change="unchanged", delta_pieces=0, delta_mm="0", delta_kg="0"),
                   dict(mark="E", change="removed", delta_pieces=-1, delta_mm="-1000", delta_kg="-1.578")]
        data = dict(sample(), revision="B", baseline_revision="A", changes=changes)
        self.assertIs(verify(data), True)
        for i, field, bad in ((0, "delta_mm", "1000.1"), (1, "delta_kg", "-0"),
                              (2, "delta_pieces", 1), (3, "mark", "B"), (4, "delta_mm", "1000")):
            edited = deepcopy(data)
            edited["changes"][i][field] = bad
            with self.subTest(i=i), self.assertRaises(ValueError):
                verify(edited)

    def test_malformed_result_raises_value_error(self):
        for bad in (None, [], {}, dict(sample(), rows=[{}]), dict(sample(), patterns=[None] * 3)):
            with self.assertRaises(ValueError):
                verify(bad)
