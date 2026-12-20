"""Synthetic boxes only, with independently specified volumes and contact areas."""
from copy import deepcopy
from decimal import Decimal, localcontext
from itertools import product
import unittest

from servers.concrete_geometry import review


def box(key, mark, kind, lo, hi, volume, level="L1"):
    return dict(element_id=str(key), mark=mark, kind=kind, level=level,
                min_mm=list(lo), max_mm=list(hi), volume_m3=volume)


def cube(key, x=0, y=0, z=0):
    return box(key, f"C-{key}", "column", (x, y, z), (x + 1000, y + 1000, z + 1000), "1")


class ConcreteGeometry(unittest.TestCase):
    def rejected(self, members, code):
        with self.assertRaisesRegex(ValueError, f"^CONCRETE_{code}$"):
            review(members)

    def test_stack_reports_even_exempt_contacts_and_only_deducts_scoped_bottoms(self):
        members = [
            box(4, "S", "slab", (-500, -500, 3500), (4500, 1500, 3700), "2", "L2"),
            box(3, "B", "beam", (0, 0, 3000), (4000, 300, 3500), "0.6", "L2"),
            box(2, "C", "column", (0, 0, 0), (400, 400, 3000), "0.48"),
            box(1, "F", "footing", (-1000, -1000, -500), (1000, 1000, 0), "2"),
        ]
        before = deepcopy(members)
        result = review(members)
        self.assertEqual(members, before)
        self.assertEqual(result, dict(rows=[
            dict(element_id="4", mark="S", kind="slab", level="L2", concrete_m3="2",
                 gross_formwork_m2="12.8", contact_m2="1.2", formwork_m2="11.6"),
            dict(element_id="3", mark="B", kind="beam", level="L2", concrete_m3="0.6",
                 gross_formwork_m2="5.2", contact_m2="0.12", formwork_m2="5.08"),
            dict(element_id="2", mark="C", kind="column", level="L1", concrete_m3="0.48",
                 gross_formwork_m2="4.8", contact_m2="0", formwork_m2="4.8"),
            dict(element_id="1", mark="F", kind="footing", level="L1", concrete_m3="2",
                 gross_formwork_m2="4", contact_m2="0", formwork_m2="4"),
        ], contacts=[dict(a="S", b="B", area_m2="1.2"), dict(a="B", b="C", area_m2="0.12"),
                     dict(a="C", b="F", area_m2="0.16")]))
        self.assertEqual(review(members[::-1])["rows"], result["rows"][::-1])

    def test_beam_long_sides_and_exempt_end_for_either_axis(self):
        members = [
            box(1, "B", "beam", (0, 0, 0), (4000, 200, 500), "0.4"),
            box(2, "End", "column", (-200, 0, 0), (0, 200, 500), "0.02"),
            box(3, "Left", "column", (500, 200, 0), (1500, 400, 500), "0.1"),
            box(4, "Right", "column", (500, -200, 0), (1500, 0, 500), "0.1"),
        ]
        for axis in ("x", "y"):
            with self.subTest(axis=axis):
                result = review(members)
                self.assertEqual([c["area_m2"] for c in result["contacts"]], ["0.1", "0.5", "0.5"])
                self.assertEqual([r["contact_m2"] for r in result["rows"]], ["1", "0.1", "0.5", "0.5"])
                self.assertEqual([r["formwork_m2"] for r in result["rows"]], ["3.8", "0.3", "0.7", "0.7"])
            for member in members:
                for field in ("min_mm", "max_mm"):
                    p = member[field]
                    p[0], p[1] = p[1], p[0]

    def test_partial_side_contact_clips_both_in_plane_spans(self):
        result = review([cube(1), dict(cube(2, 1000, -250, 600), kind="footing")])
        self.assertEqual(result["contacts"], [dict(a="C-1", b="C-2", area_m2="0.3")])
        self.assertEqual([r["formwork_m2"] for r in result["rows"]], ["3.7", "3.7"])

    def test_two_neighbours_share_one_side_and_touch_each_other(self):
        result = review([cube(1),
                         box(2, "A", "column", (1000, 0, 0), (1500, 500, 500), "0.125"),
                         box(3, "B", "column", (1000, 500, 0), (1500, 1000, 500), "0.125")])
        self.assertEqual([c["area_m2"] for c in result["contacts"]], ["0.25"] * 3)
        self.assertEqual([r["formwork_m2"] for r in result["rows"]], ["3.5", "0.5", "0.5"])

    def test_edge_point_and_gap_do_not_count(self):
        for offset in ((1000, 1000, 0), (1000, 1000, 1000), (1001, 0, 0), (1000, 1001, 0)):
            with self.subTest(offset=offset):
                result = review([cube(1), cube(2, *offset)])
                self.assertEqual(result["contacts"], [])
                self.assertEqual([r["contact_m2"] for r in result["rows"]], ["0", "0"])

    def test_full_batch_millimetre_grid_including_zero_net_formwork(self):
        members = [box(i, f"S.{i}", "slab", xyz, [v + 1 for v in xyz], "0.000000001")
                   for i, xyz in enumerate(product(range(4), repeat=3), 1)]
        result = review(members)
        self.assertEqual(len(result["rows"]), 64)
        self.assertEqual(len(result["contacts"]), 3 * 3 * 4 * 4)
        self.assertEqual({c["area_m2"] for c in result["contacts"]}, {"0.000001"})
        self.assertEqual({r["concrete_m3"] for r in result["rows"]}, {"0.000000001"})
        self.assertEqual(sum(r["formwork_m2"] == "0" for r in result["rows"]), 12)
        self.assertEqual(sum(Decimal(r["formwork_m2"]) for r in result["rows"]), Decimal("0.00008"))
        self.rejected(members + [cube(65, 1000)], "INVALID_MEMBERS")

    def test_rejects_coincident_contained_and_one_mm3_overlap_across_levels(self):
        for other in (cube(2), box(2, "F", "footing", (10, 10, 10), (510, 510, 510), "0.125"),
                      cube(2, 999, 999, 999)):
            with self.subTest(other=other):
                self.rejected([cube(1), dict(other, level="L2")], "VOLUME_OVERLAP")

    def test_volume_tolerance_is_inclusive_and_quantity_is_geometric(self):
        with localcontext(prec=2):
            for volume in ("0.999999", "1.000001"):
                result = review([dict(cube(1), volume_m3=volume)])
                self.assertEqual(result["rows"][0]["concrete_m3"], "1")
            for volume in ("0.999998999999", "1.000001000001"):
                self.rejected([dict(cube(1), volume_m3=volume)], "VOLUME_MISMATCH")

    def test_low_decimal_precision_preserves_all_mm_digits_and_integer_zeros(self):
        members = [box(1, "S", "slab", (0, 0, 0), (1234, 567, 890), "0.622713"),
                   box(2, "B", "beam", (0, 0, 900), (20000, 1000, 1400), "10")]
        with localcontext(prec=2):
            rows = review(members)["rows"]
        self.assertEqual([r["concrete_m3"] for r in rows], ["0.62271342", "10"])
        self.assertEqual([r["formwork_m2"] for r in rows], ["3.905458", "40"])

    def test_volume_must_be_positive_canonical_decimal_text(self):
        tiny = box(1, "S", "slab", (0, 0, 0), (1, 1, 1), "0")
        self.rejected([tiny], "INVALID_VOLUME_M3")
        for bad in ("", "01", "+1", "-1", ".999999", "1.", "1.0", "1.0000010", "1e0",
                    " 1", "1\n", "１", "NaN", "Infinity", 1, 1.0, True, None, []):
            with self.subTest(bad=bad):
                self.rejected([dict(cube(1), volume_m3=bad)], "INVALID_VOLUME_M3")

    def test_closed_batch_and_member_shape(self):
        for batch in (None, [], {}, (cube(1),)):
            self.rejected(batch, "INVALID_MEMBERS")
        member = cube(1)
        partial = [{k: v for k, v in member.items() if k != field} for field in member]
        for row in (None, [], dict(member, extra=1), *partial):
            self.rejected([row], "INVALID_MEMBER")

    def test_revit_element_id_is_positive_and_exact(self):
        key = str(2**63 - 1)
        self.assertEqual(review([cube(key)])["rows"][0]["element_id"], key)
        for bad in ("", "0", "01", "+1", "-1", "1.0", "1\n", "１", str(2**63), 1, True, [], None):
            with self.subTest(bad=bad):
                self.rejected([dict(cube(1), element_id=bad)], "INVALID_ELEMENT_ID")

    def test_unique_identity_by_element_and_mark(self):
        other = cube(2, 1500)
        self.rejected([cube(1), dict(other, element_id="1")], "DUPLICATE_ELEMENT_ID")
        for mark in ("C-1", "c-1"):
            self.rejected([cube(1), dict(other, mark=mark)], "DUPLICATE_MARK")

    def test_invalid_kind_mark_and_level(self):
        for field in ("kind", "mark", "level"):
            for bad in ("", " ", " C", "C\n", "C/1", 1, True, [], None):
                with self.subTest(field=field, bad=bad):
                    self.rejected([dict(cube(1), **{field: bad})], "INVALID_" + field.upper())
        self.rejected([dict(cube(1), kind="wall")], "INVALID_KIND")

    def test_points_have_three_strict_integers(self):
        for field in ("min_mm", "max_mm"):
            for bad in (None, "123", [], [1, 2], [1, 2, 3, 4], (1, 2, 3), [0, "1", 2],
                        [1.0, 2, 3], [1, 2, True]):
                with self.subTest(field=field, bad=bad):
                    self.rejected([dict(cube(1), **{field: bad})], "INVALID_" + field.upper())

    def test_degenerate_or_reversed_box_on_each_axis(self):
        for axis in range(3):
            for span in (0, -1):
                member = cube(1)
                member["max_mm"][axis] = span
                self.rejected([member], "INVALID_BOX")

    def test_square_plan_beam_has_no_long_axis(self):
        self.rejected([dict(cube(1), kind="beam")], "AMBIGUOUS_BEAM_AXIS")
