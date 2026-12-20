"""Synthetic centre lines in mm. No connection to Revit."""
from copy import deepcopy
from decimal import localcontext
import math
import unittest

from servers.bbs_geometry import review


def line(a=(0, 0, 0), b=(100, 0, 0), length="100"):
    return dict(kind="line", a=list(a), b=list(b), length_mm=length,
                mid=[round((x + y) / 2, 6) for x, y in zip(a, b)])


def arc(a=(100, 0, 0), mid=(114.142136, 5.857864, 0), b=(120, 20, 0), length="31.415927"):
    return dict(kind="arc", a=list(a), mid=list(mid), b=list(b), length_mm=length)


def offset_bar():
    return [line(), arc(), line((120, 20, 0), (120, 70, 0), "50"),
            arc((120, 70, 0), (125.857864, 84.142136, 0), (140, 90, 0)),
            line((140, 90, 0), (160, 90, 0), "20")]


class BbsGeometry(unittest.TestCase):
    def test_straight_diagonal(self):
        row = line((1, 0, -2), (4, 4, -14), "13")
        self.assertEqual(review([row]), dict(unit_mm="13", bends=0, profile="L13"))

    def test_signed_bends_and_exact_decimal_total(self):
        segments = offset_bar()
        original = deepcopy(segments)
        with localcontext() as ctx:
            ctx.prec = 2
            result = review(segments)
        self.assertEqual(result, dict(unit_mm="232.831854", bends=2,
                                      profile="L100 A+90R20 L50 A-90R20 L20"))
        self.assertEqual(segments, original)

    def test_translated_oblique_plane(self):
        segments = offset_bar()
        expected = review(segments)
        # The in-plane basis vectors are (0.6, 0, 0.8) and (-0.64, 0.6, 0.48).
        for row in segments:
            for field in ("a", "mid", "b"):
                x, y, _ = row[field]
                row[field] = [round(123456 + 0.6*x - 0.64*y, 6), round(-10 + 0.6*y, 6),
                              round(40 + 0.8*x + 0.48*y, 6)]
        self.assertEqual(review(segments), expected)

    def test_two_tangent_arcs_have_same_sense(self):
        rows = [arc(), arc((120, 20, 0), (114.142136, 34.142136, 0), (100, 40, 0))]
        self.assertEqual(review(rows)["profile"], "A+90R20 A+90R20")

    def test_shallow_rounded_arc_and_small_real_kink(self):
        # 1 degree at R5. Rounding both half-chords changes the observed tangent.
        row = arc((0, 0, 0), (0.043633, 0.00019, 0), (0.087262, 0.000762, 0), "0.087266")
        straight = line((-100, 0, 0), (0, 0, 0))
        self.assertEqual(review([straight, row])["unit_mm"], "100.087266")
        with self.assertRaisesRegex(ValueError, "NOT_TANGENT"):
            review([straight, line((0, 0, 0), (100, 0.0005, 0))])

    def test_135_degree_bend_in_both_directions(self):
        row = arc((20, 0, 0), (7.653669, 18.477591, 0), (-14.142136, 14.142136, 0), "47.12389")
        for path in ([row], [dict(row, a=row["b"], b=row["a"])]):
            self.assertEqual(review(path), dict(unit_mm="47.12389", bends=1, profile="A+135R20"))

    def test_vertical_semicircle_with_tangent_legs(self):
        rows = [line((-100, 0, 0), (0, 0, 0)),
                arc((0, 0, 0), (20, 0, 20), (0, 0, 40), "62.831853"),
                line((0, 0, 40), (-100, 0, 40))]
        self.assertEqual(review(rows), dict(unit_mm="262.831853", bends=1,
                                            profile="L100 A+180R20 L100"))

    def test_crossing_hook_is_included(self):
        rows = [line(), arc(), line((120, 20, 0), (120, 80, 0), "60"),
                arc((120, 80, 0), (114.142136, 94.142136, 0), (100, 100, 0)),
                line((100, 100, 0), (70, 100, 0), "30"),
                arc((70, 100, 0), (55.857864, 94.142136, 0), (50, 80, 0)),
                line((50, 80, 0), (50, -10, 0), "90")]
        self.assertEqual(review(rows)["unit_mm"], "374.247781")

    def test_segment_count_and_type(self):
        rows = [line((i, 0, 0), (i+1, 0, 0), "1") for i in range(33)]
        self.assertEqual(review(rows[:32])["unit_mm"], "32")
        for invalid in (rows, [], (), {}, None):
            with self.assertRaisesRegex(ValueError, "INVALID_SEGMENTS"):
                review(invalid)

    def test_exact_keys_and_supported_segment_kinds(self):
        missing = line()
        del missing["mid"]
        for row in (None, [], {}, missing, dict(line(), radius=3), dict(line(), kind=[]),
                    dict(line(), kind="spline"), dict(line(), kind="Line")):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, "INVALID_SEGMENT"):
                review([row])

    def test_finite_xyz_six_decimal_places(self):
        for point in (None, (0, 0, 0), [0, 0], [0, 0, 0, 0], [False, 0, 0], ["0", 0, 0],
                      [0, math.nan, 0], [math.inf, 0, 0], [0, 0, -math.inf],
                      [0, 0, 10**500], [0.0000001, 0, 0]):
            with self.subTest(point=point), self.assertRaisesRegex(ValueError, "POINT|PRECISION"):
                review([dict(line(), a=point)])

    def test_canonical_length(self):
        for bad in (None, False, 100, 100.0, "0", "01", "0100", "+100", "-100", "100.0", "100.",
                    "100.0000001", ".1", "100\n", " 100", "1e2", "100,1", "NaN", "١٠٠", "9"*26):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, "INVALID_LENGTH"):
                review([line(length=bad)])

    def test_inclusive_tolerance_then_sum_source_lengths(self):
        for length in ("99.999", "100.001", "100.000001"):
            self.assertEqual(review([line(length=length)])["unit_mm"], length)
        for length in ("99.998999", "100.001001"):
            with self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
                review([line(length=length)])

    def test_equal_and_opposite_errors_do_not_cancel(self):
        with self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
            review([line(length="99.998"), arc(length="31.417927")])
        for mismatch in ("28.284271", "31.413", "31.418"):
            with self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
                review([arc(length=mismatch)])

    def test_repeated_points_and_collinear_arc(self):
        for row in (dict(line(), b=[0, 0, 0]), dict(arc(), mid=[120, 20, 0]),
                    dict(line(), kind="arc")):
            with self.assertRaisesRegex(ValueError, "DEGENERATE"):
                review([row])

    def test_midpoint_must_bisect_the_segment(self):
        for row in (dict(line(), mid=[50, 0.01, 0]), dict(line(), mid=[60, 0, 0]),
                    dict(arc(), mid=[112, 4, 0])):
            with self.assertRaisesRegex(ValueError, "MIDPOINT"):
                review([row])

    def test_major_arc_even_with_correct_length(self):
        row = arc((0, 0, 0), (14.142136, 34.142136, 0), (-20, 20, 0), "94.24778")
        with self.assertRaisesRegex(ValueError, "ARC_OVER_180"):
            review([row])

    def test_order_and_continuity(self):
        for rows in ([arc(), line()], [line(), line((100.01, 0, 0), (200.01, 0, 0))]):
            with self.assertRaisesRegex(ValueError, "DISCONTINUOUS"):
                review(rows)

    def test_directed_tangency_at_each_join(self):
        for rows in ([line(), line((100, 0, 0), (0, 0, 0))],
                     [line(), line((100, 0, 0), (100, 100, 0))],
                     [line((100, 100, 0), (100, 0, 0)), arc()],
                     [arc(), line((120, 20, 0), (120, -80, 0))],
                     [arc(), arc((120, 20, 0), (105.857864, 25.857864, 0), (100, 40, 0))]):
            with self.assertRaisesRegex(ValueError, "NOT_TANGENT"):
                review(rows)

    def test_tangent_bends_in_different_planes(self):
        rows = offset_bar()[:3] + [arc((120, 70, 0), (120, 84.142136, 5.857864), (120, 90, 20))]
        with self.assertRaisesRegex(ValueError, "NONPLANAR"):
            review(rows)
