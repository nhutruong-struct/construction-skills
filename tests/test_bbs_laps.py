"""Synthetic centre lines and independent lap declarations in millimetres."""
from copy import deepcopy
from decimal import localcontext
from itertools import product
from math import cos, radians, sin
import unittest

from servers.bbs_laps import review


def bar(mark, element, a, b, length="1000"):
    mid = [round((x + y) / 2, 6) for x, y in zip(a, b)]
    segment = dict(kind="line", a=a, b=b, mid=mid, length_mm=length)
    return dict(mark=mark, element_id=element, host_id="101", host_mark="D1", level="L1",
                role="main", grade="G1", shape="S1", diameter_mm="15.9", quantity=1, hooks=0,
                segments=[segment])


def pair(a="A", b="B", overlap="400", cap="20"):
    return dict(a=a, b=b, overlap_mm=overlap, max_center_distance_mm=cap)


def measured(pairs, mm):
    return [dict(item, measured_center_distance_mm=mm) for item in pairs]


class BbsLaps(unittest.TestCase):
    def setUp(self):
        self.a = bar("A", "201", [0, 0, 0], [1000, 0, 0])
        self.b = bar("B", "202", [600, 15.9, 0], [1600, 15.9, 0])
        self.bars = [self.a, self.b]

    def test_tangent_lines_keep_source_and_return_fresh_rows(self):
        pairs = [pair()]
        original = deepcopy((self.bars, pairs))
        result = review(self.bars, pairs)
        self.assertEqual(result, measured(pairs, "15.9"))
        self.assertIsNot(result[0], pairs[0])
        self.assertEqual((self.bars, pairs), original)

    def test_only_declared_pairs_no_inferred_length(self):
        self.assertEqual(review([], []), [])
        self.assertEqual(review(self.bars, []), [])
        extra = dict(self.b, element_id="203", mark="C", quantity=6, hooks=2)
        self.assertEqual(review(self.bars + [extra], [pair()]), measured([pair()], "15.9"))

    def test_shared_bar_and_declaration_order(self):
        c = bar("C", "203", [1300, 0, 0], [2300, 0, 0])
        pairs = [pair("C", "B", "300"), pair()]
        self.assertEqual(review([self.b, self.a, c], pairs), measured(pairs, "15.9"))

    def test_duplicate_element_across_two_pairs(self):
        c = bar("C", "201", [1300, 0, 0], [2300, 0, 0])
        with self.assertRaisesRegex(ValueError, "BBS_LAP_DUPLICATE_ID"):
            review(self.bars + [c], [pair(), pair("B", "C", "300")])

    def test_oblique_3d_and_all_endpoint_orders(self):
        # Both follow (2, 3, 6), with a perpendicular offset (15, -10, 0).
        a = bar("A", "201", [10, -20, 40], [210, 280, 640], "700")
        b = bar("B", "202", [145, 150, 400], [405, 540, 1180], "910")
        for ra, rb, swap in product((False, True), repeat=3):
            bars = deepcopy([a, b])
            for row, reverse in zip(bars, (ra, rb)):
                if reverse:
                    line = row["segments"][0]
                    line["a"], line["b"] = line["b"], line["a"]
            pairs = [pair("B", "A", "280") if swap else pair(overlap="280")]
            with self.subTest(ra=ra, rb=rb, swap=swap):
                self.assertEqual(review(bars, pairs), measured(pairs, "18.027756"))

    def test_irrational_projection_and_decimal_context(self):
        a = bar("A", "201", [0, 0, 0], [1000, 1000, 0], "1414.213562")
        b = bar("B", "202", [500, 500, 16], [1500, 1500, 16], "1414.213562")
        pairs = [pair(overlap="707.106781")]
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertEqual(review([a, b], pairs), measured(pairs, "16"))
        with self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
            review([a, b], [pair(overlap="500")])

    def test_inclusive_tolerance_without_rounding(self):
        for value in ("399.999", "400.001"):
            pairs = [pair(overlap=value)]
            self.assertEqual(review(self.bars, pairs), measured(pairs, "15.9"))
        for value in ("399.998999", "400.001001", "1000"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
                review(self.bars, [pair(overlap=value)])

    def test_gap_touch_containment_equal_and_shared_endpoint(self):
        for start, end in ((1001, 2001), (1000, 2000), (-1000, 0), (100, 900), (-1, 1001),
                           (0, 1000), (0, 800), (600, 1000), (0, 1100), (-200, 1000)):
            b = bar("B", "202", [start, 16, 0], [end, 16, 0], str(end - start))
            with self.subTest(span=(start, end)), self.assertRaisesRegex(ValueError, "NOT_PARTIAL"):
                review([self.a, b], [pair()])

    def test_overlap_is_axial_and_collision_is_transverse(self):
        for y, z in ((0, 0), (15.899997, 0), (-9, 12)):
            b = bar("B", "202", [600, y, z], [1600, y, z])
            with self.subTest(y=y, z=z), self.assertRaisesRegex(ValueError, "INTERSECTION"):
                review([self.a, b], [pair()])
        b = bar("B", "202", [600, -12, 12], [1600, -12, 12])
        self.assertEqual(review([self.a, b], [pair()]), measured([pair()], "16.970563"))

    def test_skew_and_perpendicular(self):
        for end in ([1600, 16, 0.000005], [600, 16, 1000]):
            b = bar("B", "202", [600, 16, 0], end)
            with self.subTest(end=end), self.assertRaisesRegex(ValueError, "NOT_PARALLEL"):
                review([self.a, b], [pair()])

    def test_explicit_limit_for_whole_lap_in_3d(self):
        with self.assertRaisesRegex(ValueError, "BBS_LAP_INVALID_PAIR"):
            review(self.bars, [dict(a="A", b="B", overlap_mm="400")])
        for y, z in ((10_000, 0), (0, -10_000), (12, 16.000003), (20.000003, 0)):
            b = bar("B", "202", [600, y, z], [1600, y, z])
            with self.subTest(y=y, z=z), self.assertRaisesRegex(ValueError, "BBS_LAP_CENTER_DISTANCE_EXCEEDED"):
                review([self.a, b], [pair()])
        b = bar("B", "202", [600, 12, 16], [1600, 12, 16])
        self.assertEqual(review([self.a, b], [pair()]), measured([pair()], "20"))
        # A rounded, almost parallel bar is within tolerance at one end only.
        b = bar("B", "202", [600, 20.000002, 0], [1600, 20.000005, 0])
        with self.assertRaisesRegex(ValueError, "BBS_LAP_CENTER_DISTANCE_EXCEEDED"):
            review([self.a, b], [pair()])
        pairs = [pair(cap="20.001")]
        self.assertEqual(review([self.a, b], pairs), measured(pairs, "20.000003"))

    def test_unusually_large_design_limit_preserves_actual_measurement(self):
        b = bar("B", "202", [600, 1_000_000, 0], [1600, 1_000_000, 0])
        pairs = [pair(cap="9999999999999999999999999")]
        self.assertEqual(review([self.a, b], pairs), measured(pairs, "1000000"))
        with self.assertRaisesRegex(ValueError, "BBS_LAP_INVALID_PAIR"):
            review([self.a, b], measured(pairs, "1"))

    def test_rounded_rotations_at_contact_and_real_divergence(self):
        for angle in (12.5, 30, 45, 77):
            c, s = cos(radians(angle)), sin(radians(angle))

            def point(x, y):
                return [round(x*c-y*s, 6), round(x*s+y*c, 6), 0]

            a = bar("A", "201", point(0, 0), point(1000, 0))
            for y in (15.9, 17):
                b = bar("B", "202", point(600, y), point(1600, y))
                for declaration in (pair(cap=str(y)), pair("B", "A", cap=str(y))):
                    with self.subTest(angle=angle, y=y, pair=declaration):
                        row, = review([a, b], [declaration])
                        self.assertAlmostEqual(float(row.pop("measured_center_distance_mm")), y, delta=0.000002)
                        self.assertEqual(row, declaration)
            b = bar("B", "202", point(600, 17),
                    point(600 + 1000*cos(radians(1)), 17 + 1000*sin(radians(1))))
            with self.assertRaisesRegex(ValueError, "NOT_PARALLEL"):
                review([a, b], [pair()])

    def test_host_material_and_diameter_must_match(self):
        for key, value in (("host_id", "102"), ("host_mark", "D2"), ("level", "L2"),
                           ("grade", "G2"), ("diameter_mm", "16")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "BAR_MISMATCH"):
                review([self.a, dict(self.b, **{key: value})], [pair()])

    def test_single_unhooked_straight_bar(self):
        segments = self.b["segments"]
        for change in (dict(quantity=2), dict(quantity=True), dict(quantity=1.0),
                       dict(hooks=1), dict(hooks=False), dict(hooks=0.0), dict(segments=[]),
                       dict(segments=segments * 2), dict(segments=[dict(segments[0], kind="arc")])):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "SINGLE_STRAIGHT"):
                review([self.a, dict(self.b, **change)], [pair()])

    def test_ambiguous_missing_or_repeated_reference(self):
        for pairs in ([pair(), pair()], [pair(), pair("B", "A")], [pair("A", "A")],
                      [pair("A", "C")], [pair("A", "b")], [pair([], "A")]):
            with self.subTest(pairs=pairs), self.assertRaises(ValueError):
                review(self.bars, pairs)
        for change in (dict(mark="A"), dict(mark="a"), dict(mark=""), dict(element_id="201"),
                       dict(host_id="202"), dict(element_id=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review([self.a, dict(self.b, **change)], [pair()])

    def test_positive_canonical_dimensions(self):
        for bad in ("0", "-400", "0400", "400.0", "400 ", "+400", "4e2", "NaN", "Infinity",
                    "4" * 65, "４００", None, 400, True):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "INVALID_DIMENSION"):
                review(self.bars, [pair(overlap=bad)])
            with self.subTest(cap=bad), self.assertRaisesRegex(ValueError, "INVALID_DIMENSION"):
                review(self.bars, [pair(cap=bad)])
            with self.subTest(diameter=bad), self.assertRaisesRegex(ValueError, "INVALID_DIMENSION"):
                review([dict(row, diameter_mm=bad) for row in self.bars], [pair()])

    def test_invalid_source_segment(self):
        for change in (dict(length_mm="980"), dict(mid=[1000, 0, 0]), dict(a=[0, 0]),
                       dict(a=[True, 0, 0]), dict(b=[600, 15.9, 0]), dict(b=[0, float("nan"), 0])):
            bad = dict(self.b, segments=[dict(self.b["segments"][0], **change)])
            with self.subTest(change=change), self.assertRaises(ValueError):
                review([self.a, bad], [pair()])

    def test_invalid_lists_rows_and_fields(self):
        for bad in (None, {}, [None], [{}]):
            with self.assertRaises(ValueError):
                review(bad, [pair()])
            with self.assertRaises(ValueError):
                review(self.bars, bad)
        with self.assertRaises(ValueError):
            review(self.bars, [dict(pair(), inferred=True)])
        for field in ("host_id", "host_mark", "grade", "element_id", "level", "segments",
                      "quantity", "hooks", "diameter_mm"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                review([self.a, {k: v for k, v in self.b.items() if k != field}], [pair()])
