"""Synthetic dwg_query_entities extracts only. No bridge or drawing is opened."""
from copy import deepcopy
from decimal import localcontext
import json
from math import hypot, nextafter
import unittest

from servers.verify_cad import review


LAYER = "CS06_TEST"
BAD_NUMBERS = (True, False, None, "0", [], {}, float("nan"), float("inf"), -float("inf"), 10**400)


def rectangle(width=4800, height=3000, x=0, y=0, z=0, *, right=None, top=None):
    # Supply endpoints independently when float addition would change the extract.
    right = x + width if right is None else right
    top = y + height if top is None else top
    corners = [(x, y), (right, y), (right, top), (x, top)]

    def point(p):
        return dict(x=p[0], y=p[1], z=z)

    return [
        dict(handle=handle, type="Line", layer=LAYER, color_index=256, extents=None,
             start=point(a), end=point(b), length=length)
        for handle, a, b, length in zip(("A", "B", "F", "10"), corners,
                                        corners[1:] + corners[:1], (width, height) * 2)
    ]


def check(rows):
    return review(rows, LAYER, 4800, 3000)


class VerifyCad(unittest.TestCase):
    def test_bridge_shape_and_measured_result_without_mutation(self):
        rows = rectangle(x=-850, y=125.75)
        rows[0]["extents"] = {"min": rows[0]["start"], "max": rows[0]["end"]}
        before = deepcopy(rows)
        result = check(rows)
        self.assertEqual(result, dict(
            status="review_required", write_allowed=False, layer=LAYER, units="mm",
            handles=["A", "B", "F", "10"], line_count=4, corner_count=4, closed=True,
            width_mm=4800, height_mm=3000, perimeter_mm=15600, area_mm2=14_400_000,
            tolerance_mm=0.5))
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), check(rows))
        self.assertEqual(rows, before)

    def test_unordered_reversed_lines_far_from_origin(self):
        rows = rectangle(x=25_000_000.125, y=-30_000_000.25)
        rows[0].update(handle="000a", type="LINE", layer=LAYER.lower())
        for i in (0, 3):
            rows[i]["start"], rows[i]["end"] = rows[i]["end"], rows[i]["start"]
        self.assertEqual(check([rows[i] for i in (2, 0, 3, 1)]), check(rectangle()))

    def test_custom_layer_and_reference_dimensions(self):
        rows = [dict(row, layer="A-KHUNG") for row in rectangle(7200, 7200)]
        self.assertEqual(review(rows, "A-KHUNG", 7200, 7200)["area_mm2"], 51_840_000)

    def test_half_mm_is_inclusive_and_does_not_replace_measurements(self):
        for delta in (-0.5, 0.5):
            w, h = 4800 + delta, 3000 - delta
            result = check(rectangle(w, h))
            self.assertEqual((result["width_mm"], result["height_mm"]), (w, h))
            self.assertEqual(result["area_mm2"], w * h)
        self.assertEqual(check(rectangle(4800.25, 3000.25))["perimeter_mm"], 15601)

    def test_decimal_endpoints_at_both_limits_on_each_axis(self):
        for w, h, x, y, right, top in (
            (4800.5, 2999.5, 3392.37, 5192.55, 8192.87, 8192.05),
            (4799.5, 3000.5, 3392.55, 5191.53, 8192.05, 8192.03),
        ):
            with self.subTest(width=w, height=h), localcontext() as ctx:
                ctx.prec = 3
                rows = rectangle(w, h, x, y, right=right, top=top)
                result = json.loads(json.dumps(check(rows), allow_nan=False))
                self.assertEqual((result["width_mm"], result["height_mm"]), (w, h))
                self.assertEqual(result["perimeter_mm"], 2 * (w + h))
                self.assertEqual(result["area_mm2"], w * h)
                self.assertEqual(result["tolerance_mm"], 0.5)
                self.assertEqual(ctx.prec, 3)

    def test_decimal_design_compared_before_conversion_to_float(self):
        result = review(rectangle(1.1, 0.6), LAYER, 0.6, 1.1)
        self.assertEqual((result["width_mm"], result["height_mm"]), (1.1, 0.6))

    def test_moving_one_endpoint_just_outside_each_limit_is_rejected(self):
        # A float subtraction would erase the smallest possible shift from zero.
        step = nextafter(0.0, 1.0)
        for delta, origin in ((0.5, -step), (-0.5, step)):
            w, h = 4800 + delta, 3000 + delta
            with self.subTest(delta=delta, axis="X"), self.assertRaisesRegex(ValueError, "WIDTH_DEVIATION"):
                check(rectangle(width=w, x=origin, right=w))
            with self.subTest(delta=delta, axis="Y"), self.assertRaisesRegex(ValueError, "HEIGHT_DEVIATION"):
                check(rectangle(height=h, y=origin, top=h))

    def test_each_axis_checked_without_rounding_scaling_or_swapping(self):
        for width, height, axis in ((4800.500001, 3000, "WIDTH"), (4799.499999, 3000, "WIDTH"),
                                    (4800, 3000.500001, "HEIGHT"), (4800, 2999.499999, "HEIGHT"),
                                    (3000, 4800, "WIDTH"), (4.8, 3, "WIDTH")):
            with self.subTest(width=width, height=height):
                with self.assertRaisesRegex(ValueError, axis + "_DEVIATION"):
                    check(rectangle(width, height))

    def test_invalid_reference_values(self):
        rows = rectangle()
        for value in (*BAD_NUMBERS, 0, -1):
            with self.assertRaises(ValueError):
                review(rows, LAYER, value, 3000)
            with self.assertRaises(ValueError):
                review(rows, LAYER, 4800, value)
        for layer in (None, "", " ", " A", "A\nB", "A" * 513):
            with self.assertRaisesRegex(ValueError, "BAD_LAYER"):
                review(rows, layer, 4800, 3000)

    def test_incomplete_extra_or_wrapped_extract(self):
        rows = rectangle()
        for value in (None, [], tuple(rows), {"entities": rows}, rows[:3], rows + rows[:1],
                      [None, *rows[1:]]):
            with self.assertRaises(ValueError):
                check(value)
        for key in ("handle", "type", "layer", "start", "end", "length"):
            rows = rectangle()
            del rows[2][key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                check(rows)

    def test_wrong_entity_or_layer_never_filtered_out(self):
        for key, value in (("layer", "0"), ("layer", LAYER + " "), ("layer", []),
                           ("type", "Polyline"), ("type", None)):
            rows = rectangle()
            rows[3][key] = value
            with self.assertRaises(ValueError):
                check(rows)

    def test_handles_must_be_unique_nonzero_hex_strings(self):
        for handle in ("A", "a", "00a", "0", "000", "", "G", "0xC", "+A", "A ", "F" * 17, 12, None):
            rows = rectangle()
            rows[1]["handle"] = handle
            with self.subTest(handle=handle), self.assertRaisesRegex(ValueError, "HANDLE"):
                check(rows)

    def test_finite_xyz_required_on_both_ends(self):
        for end in ("start", "end"):
            for axis in ("x", "y", "z"):
                rows = rectangle()
                del rows[0][end][axis]
                with self.assertRaisesRegex(ValueError, "BAD_POINT"):
                    check(rows)
                for value in BAD_NUMBERS:
                    rows[0][end][axis] = value
                    with self.assertRaisesRegex(ValueError, "BAD_MM"):
                        check(rows)
            rows = rectangle()
            rows[0][end] = [0, 0, 0]
            with self.assertRaisesRegex(ValueError, "BAD_POINT"):
                check(rows)

    def test_reject_off_plane_even_if_xy_projection_matches(self):
        rows = rectangle()
        rows[1]["end"]["z"] = 0.001
        for case in (rows, rectangle(z=50)):
            with self.assertRaisesRegex(ValueError, "WRONG_PLANE"):
                check(case)

    def test_bridge_length_must_match_endpoints(self):
        for value in (*BAD_NUMBERS, 0, -4800, 4800.1):
            rows = rectangle()
            rows[0]["length"] = value
            with self.assertRaises(ValueError):
                check(rows)
        rows = rectangle(4802)
        rows[0]["length"] = 4800
        with self.assertRaisesRegex(ValueError, "INCONSISTENT_LENGTH"):
            check(rows)

    def test_duplicate_edge_with_distinct_handle_and_reversed_direction(self):
        rows = rectangle()
        rows[2].update(start=rows[0]["end"], end=rows[0]["start"])
        with self.assertRaisesRegex(ValueError, "DUPLICATE_SIDE"):
            check(rows)

    def test_zero_length_and_crossing_diagonals(self):
        rows = rectangle()
        rows[0].update(end=rows[0]["start"], length=0)
        with self.assertRaisesRegex(ValueError, "INVALID_SIDE"):
            check(rows)
        rows = rectangle()
        rows[0]["end"], rows[2]["start"] = rows[2]["start"], rows[0]["end"]
        rows[0]["length"] = rows[2]["length"] = hypot(4800, 3000)
        with self.assertRaisesRegex(ValueError, "INVALID_SIDE"):
            check(rows)

    def test_closed_trapezoid_with_correct_extents_and_near_nominal_lengths(self):
        rows = rectangle()
        rows[1]["end"]["x"] = rows[2]["start"]["x"] = 4799.75
        rows[1]["length"] = hypot(0.25, 3000)
        rows[2]["length"] = 4799.75
        with self.assertRaisesRegex(ValueError, "INVALID_SIDE"):
            check(rows)

    def test_short_gap_or_displaced_edge_cannot_be_snapped_closed(self):
        rows = rectangle()
        rows[0]["end"]["x"] -= 0.001
        rows[0]["length"] -= 0.001
        shifted = rectangle()
        for end in ("start", "end"):
            shifted[1][end]["x"] -= 0.25
        gap = rectangle(4800.5, x=3392.37, right=8192.87)
        gap[0]["end"]["x"] = nextafter(8192.87, 0)
        for case in (rows, shifted, gap):
            with self.assertRaisesRegex(ValueError, "NOT_CLOSED_RECTANGLE"):
                check(case)
