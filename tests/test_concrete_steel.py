"""Offline steel test fixtures in millimetres."""
from copy import deepcopy
from decimal import ROUND_DOWN, localcontext
import unittest

from servers.concrete_steel import review


def bar(**overrides):
    return dict({"element_id": "301", "host_id": "101", "diameter_mm": "16", "length_mm": "1000",
                 "start_mm": [0, 0, 50], "end_mm": [0, 0, 1050]}, **overrides)


class ConcreteSteel(unittest.TestCase):
    def setUp(self):
        self.column = dict(element_id="101", mark="C-1", kind="column", level="L1",
                           min_mm=[-150, -225, 0], max_mm=[150, 225, 3000], volume_m3="0.405")
        self.beam = dict(element_id="102", mark="D-1", kind="beam", level="L1",
                         min_mm=[150, -150, 2400], max_mm=[4950, 150, 3000], volume_m3="0.864")
        self.members = [self.column, self.beam]

    def test_empty_schedule(self):
        self.assertEqual(review(self.members, []),
                         {"bars": [], "total_length_mm": "0", "total_mass_kg": "0"})

    def test_nominal_diameter_and_host_mapping(self):
        bars = [bar(element_id="302", host_id="102", diameter_mm="15.875",
                    start_mm=[1200, 0, 2600], end_mm=[200, 0, 2600]),
                bar(start_mm=[-90, 0, 50], end_mm=[-90, 0, 2950], length_mm="2900")]
        original = deepcopy(bars)
        result = review(self.members, bars)
        self.assertEqual(bars, original)
        self.assertEqual(result, dict(bars=[dict(bars[0], mark="D-1", mass_kg="1.554"),
                                            dict(bars[1], mark="C-1", mass_kg="4.577")],
                                      total_length_mm="3900", total_mass_kg="6.131"))

    def test_round_before_sum_and_ignore_callers_decimal_context(self):
        bars = [bar(), bar(element_id="302", start_mm=[50, 0, 50], end_mm=[50, 0, 1050])]
        with localcontext() as ctx:
            ctx.prec = 2
            ctx.rounding = ROUND_DOWN
            result = review(self.members, bars)
        # Each weighs 1.578336... kg. Rounding after summation would give 3.157 kg.
        self.assertEqual(result["total_mass_kg"], "3.156")
        self.assertEqual(result["total_length_mm"], "2000")

    def test_length_measurement_tolerance_inclusive(self):
        for length in ("999.999", "1000.001"):
            with self.subTest(length=length):
                result = review(self.members, [bar(length_mm=length)])
                self.assertEqual(result["total_length_mm"], length)
        for length in ("999.99899", "1000.00101", "1"):
            with self.subTest(length=length), self.assertRaisesRegex(ValueError, "LENGTH_MISMATCH"):
                review(self.members, [bar(length_mm=length)])

    def test_noncanonical_or_nonpositive_dimensions(self):
        for field in ("length_mm", "diameter_mm"):
            for bad in (None, True, 15, 15.875, "0", "0.0", "-8", "01", ".6", "1.60",
                        "16 ", "16\n", "1.6e1", "NaN", "Infinity", "1" * 26):
                with self.subTest(field=field, value=bad), self.assertRaisesRegex(ValueError, "DIMENSION"):
                    review(self.members, [bar(**{field: bad})])

    def test_id_domain_and_host(self):
        for field in ("element_id", "host_id"):
            for bad in ([], True, 301, "001", "0", "-3", "٠١", str(2**63)):
                with self.subTest(field=field, value=bad), self.assertRaisesRegex(ValueError, "BAR_ID"):
                    review(self.members, [bar(**{field: bad})])
        with self.assertRaisesRegex(ValueError, "UNKNOWN_BAR_HOST"):
            review(self.members, [bar(host_id="999")])
        with self.assertRaisesRegex(ValueError, "OUTSIDE_HOST"):
            review(self.members, [bar(host_id="102")])

    def test_no_duplicate_bar_or_member_id(self):
        for bars in ([bar(), bar()], [bar(element_id="101")], [bar(element_id="102")]):
            with self.subTest(bars=bars), self.assertRaisesRegex(ValueError, "DUPLICATE_BAR_ID"):
                review(self.members, bars)

    def test_integer_xyz_and_one_axis(self):
        for point in ([True, 0, 50], [0.0, 0, 50], (0, 0, 50), [0, 0], None):
            with self.subTest(point=point), self.assertRaisesRegex(ValueError, "BAR_POINT"):
                review(self.members, [bar(start_mm=point)])
        for point in ([0, 0, 50], [1, 0, 1050], [0, 1, 1050]):
            with self.subTest(point=point), self.assertRaisesRegex(ValueError, "BAR_AXIS"):
                review(self.members, [bar(end_mm=point)])

    def test_cylinder_tangent_to_host_is_inside(self):
        # Reversed Y direction. The radius reaches the X and Z boundaries.
        row = bar(start_mm=[142, 225, 8], end_mm=[142, -225, 8], length_mm="450")
        self.assertEqual(review(self.members, [row])["total_length_mm"], "450")
        for bad in (dict(row, diameter_mm="16.001"),
                    dict(row, start_mm=[142, 226, 8], length_mm="451"),
                    dict(row, end_mm=[142, -226, 8], length_mm="451")):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "OUTSIDE_HOST"):
                review(self.members, [bad])

    def test_coaxial_overlap_even_if_reversed_or_different_diameter(self):
        for a, b in ((50, 1050), (1050, 50), (900, 200), (1600, 1049), (49, 51)):
            other = bar(element_id="302", diameter_mm="8", start_mm=[0, 0, a],
                        end_mm=[0, 0, b], length_mm=str(abs(a - b)))
            with self.subTest(a=a, b=b), self.assertRaisesRegex(ValueError, "BAR_OVERLAP"):
                review(self.members, [bar(), other])

    def test_end_to_end_is_not_overlapping(self):
        other = bar(element_id="302", start_mm=[0, 0, 2050], end_mm=[0, 0, 1050])
        self.assertEqual(review(self.members, [other, bar()])["total_length_mm"], "2000")

    def test_exact_fields_and_batch_limit(self):
        for invalid in (None, {}, [None], [{}], [bar(count=4)], [bar()] * 257):
            with self.assertRaisesRegex(ValueError, "INVALID_BAR"):
                review(self.members, invalid)
        bars = [bar(element_id=str(1000 + i), start_mm=[0, 0, 10 * i],
                    end_mm=[0, 0, 10 * i + 10], length_mm="10") for i in range(256)]
        self.assertEqual(review(self.members, bars)["total_length_mm"], "2560")
