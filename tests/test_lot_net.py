"""Offline examples of physical and BOQ quantities for rectangular wall openings."""
from copy import deepcopy
from decimal import localcontext
import unittest

from jsonschema import Draft202012Validator as Schema

from servers import lot_net, lot_reconcile, qs_wall_boq


def sample(mode="above", threshold="0.25"):
    openings = [
        dict(opening_id="D1", width_mm=1000, height_mm=2100, position=dict(x_mm=0, y_mm=0)),
        dict(opening_id="V2", width_mm=500, height_mm=500, position=dict(x_mm=1000, y_mm=900)),
        dict(opening_id="V1", width_mm=400, height_mm=250, position=dict(x_mm=2000, y_mm=0)),
    ]
    wall = dict(wall_id="9", length_mm=4000, height_mm=3000, thickness_mm=200, count=1,
                openings=openings, boq=dict(item_code="W.01", unit="m3"))
    return dict(source="DEMO", revision="R1", walls=[wall], previous_boq=None,
                deduction=dict(mode=mode, threshold_m2=threshold))


def reading(wall="9", area="9.55", volume="1.91", count=3):
    return dict(wall_id=wall, area_m2=area, volume_m3=volume, opening_count=count)


class LotNet(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outputs = Schema(lot_net.output_schema())
        Schema.check_schema(cls.outputs.schema)

    def checked(self, qs, measurements):
        Schema(qs_wall_boq.spec()["inputSchema"]).validate(qs)
        Schema(lot_reconcile.measurements_schema()).validate(measurements)
        before = deepcopy((qs, measurements))
        result = lot_net.evaluate(qs, measurements)
        self.assertEqual((qs, measurements), before)
        self.outputs.validate(result)
        return result

    def test_deductions_at_quarter_square_metre_per_opening(self):
        for mode, threshold, ids, deducted, area, volume, delta, delta_volume in [
            ("all", None, ["D1", "V2", "V1"], "2.45", "9.55", "1.91", "0", "0"),
            ("none", None, [], "0", "12", "2.4", "2.45", "0.49"),
            ("above", "0.25", ["D1"], "2.1", "9.9", "1.98", "0.35", "0.07"),
            ("at_least", "0.250000", ["D1", "V2"], "2.35", "9.65", "1.93", "0.1", "0.02"),
        ]:
            with self.subTest(mode=mode):
                result = self.checked(sample(mode, threshold), [reading()])
                self.assertEqual(result, [dict(
                    wall_id="9", gross_m2="12", gross_m3="2.4", openings_m2="2.45",
                    deducted_m2=deducted, physical_m2="9.55", physical_m3="1.91",
                    boq_m2=area, boq_m3=volume, difference_m2=delta,
                    difference_m3=delta_volume, deducted_ids=ids)])

    def test_solid_and_open_walls_follow_qs_order_even_without_a_boq_code(self):
        qs = sample()
        qs["walls"].append(dict(qs["walls"][0], wall_id="2", openings=[], boq=None, thickness_mm=138.5))
        solid = reading("2", "12.000", "1.6620", 0)
        first, second = self.checked(qs, [solid, reading()])
        self.assertEqual(first["wall_id"], "9")
        self.assertEqual(second, dict(
            wall_id="2", gross_m2="12", gross_m3="1.662", openings_m2="0",
            deducted_m2="0", physical_m2="12", physical_m3="1.662", boq_m2="12",
            boq_m3="1.662", difference_m2="0", difference_m3="0", deducted_ids=[]))

    def test_measurements_cannot_use_boq_or_deducted_count(self):
        for row, reason in [(reading(area="9.9"), "LOT_AREA_MISMATCH"),
                            (reading(volume="1.98"), "LOT_VOLUME_MISMATCH"),
                            (reading(count=1), "LOT_OPENING_COUNT_MISMATCH"),
                            (reading(count=0), "LOT_OPENING_COUNT_MISMATCH")]:
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, reason):
                lot_net.evaluate(sample(), [row])

    def test_counts_must_match_per_id_even_with_correct_total(self):
        qs = sample()
        qs["walls"].append(dict(qs["walls"][0], wall_id="2", openings=[]))
        for counts in ((2, 1), (3, 1)):
            with self.subTest(counts=counts), self.assertRaisesRegex(ValueError, "LOT_OPENING_COUNT_MISMATCH"):
                lot_net.evaluate(qs, [reading(count=counts[0]), reading("2", "12", "2.4", counts[1])])

    def test_swapped_volumes_with_identical_area_and_correct_total_fail(self):
        qs = sample()
        qs["walls"].append(dict(qs["walls"][0], wall_id="2", thickness_mm=100))
        with self.assertRaisesRegex(ValueError, "LOT_VOLUME_MISMATCH"):
            lot_net.evaluate(qs, [reading("2"), reading("9", volume="0.955")])

    def test_full_batch_of_solid_walls_and_long_ids(self):
        qs = sample()
        ids = [str(10 ** 47 + i) for i in range(64)]
        qs["walls"] = [dict(qs["walls"][0], wall_id=key, openings=[]) for key in ids]
        result = self.checked(qs, [reading(key, "12", "2.4", 0) for key in reversed(ids)])
        self.assertEqual([row["wall_id"] for row in result], ids)

    def test_both_absolute_limits_are_inclusive_and_do_not_change_differences(self):
        expected = self.checked(sample(), [reading()])
        for area in ("9.549999", "9.550001000000"):
            for volume in ("1.909999", "1.910001"):
                with self.subTest(area=area, volume=volume), localcontext(prec=2):
                    self.assertEqual(self.checked(sample(), [reading("9", area, volume)]), expected)

    def test_one_trillionth_beyond_each_limit_fails_at_low_precision(self):
        with localcontext(prec=2):
            for area in ("9.549998999999", "9.550001000001"):
                with self.assertRaisesRegex(ValueError, "LOT_AREA_MISMATCH"):
                    lot_net.evaluate(sample(), [reading(area=area)])
            for volume in ("1.909998999999", "1.910001000001"):
                with self.assertRaisesRegex(ValueError, "LOT_VOLUME_MISMATCH"):
                    lot_net.evaluate(sample(), [reading(volume=volume)])

    def test_micron_thickness_keeps_twelve_decimal_places_without_exponent(self):
        qs = sample("none", None)
        wall = qs["walls"][0]
        hole = dict(wall["openings"][0], width_mm=1, height_mm=1)
        wall.update(length_mm=1001, height_mm=1001, thickness_mm=101.001, openings=[hole])
        with localcontext(prec=2):
            row, = self.checked(qs, [reading("9", "1.002", "0.101203002", 1)])
        self.assertEqual(row["gross_m3"], "0.101203103001")
        self.assertEqual(row["difference_m2"], "0.000001")
        self.assertEqual(row["difference_m3"], "0.000000101001")

    def test_reject_duplicate_missing_extra_and_replaced_measurements(self):
        qs = sample()
        qs["walls"].append(dict(qs["walls"][0], wall_id="2"))
        for rows, reason in [([reading(), reading()], "LOT_DUPLICATE_MEASUREMENT"),
                             ([reading()], "LOT_MISSING_MEASUREMENT"),
                             ([reading(), reading("3")], "LOT_MISSING_MEASUREMENT"),
                             ([reading(), reading("2"), reading("3")], "LOT_EXTRA_MEASUREMENT")]:
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, reason):
                lot_net.evaluate(qs, rows)

    def test_wall_ids_are_positive_ascii_integer_strings_even_if_both_match(self):
        for key in ("0", "09", "W9", "９", "9\n", "9" * 49, 9, True, None):
            qs = sample()
            qs["walls"][0]["wall_id"] = key
            with self.subTest(key=key), self.assertRaises(ValueError):
                lot_net.evaluate(qs, [reading(key)])

    def test_measurement_shape_and_strict_count_type(self):
        for bad in (None, {}, [], (reading(),), [None], [reading()] * 65, [dict(reading(), extra=1)]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lot_net.evaluate(sample(), bad)
        for field in reading():
            row = reading()
            del row[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                lot_net.evaluate(sample(), [row])
        for count in (-1, False, "3", 3.0, None, []):
            with self.subTest(count=count), self.assertRaises(ValueError):
                lot_net.evaluate(sample(), [reading(count=count)])

    def test_malformed_decimal_readings_never_coerce(self):
        for field in ("area_m2", "volume_m3"):
            for value in (None, True, 9.55, 1.91, "NaN", "Infinity", "0", "9.55\n", "1.91e0",
                          "9.5500000000000", "1.9100000000000"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    lot_net.evaluate(sample(), [dict(reading(), **{field: value})])

    def test_exactly_one_instance_per_wall(self):
        for count in (True, 1.0, "1", 0):
            qs = sample()
            qs["walls"][0]["count"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                lot_net.evaluate(qs, [reading()])
        qs = sample()
        qs["walls"][0]["count"] = 2
        with self.assertRaisesRegex(ValueError, "LOT_WALL_COUNT_MISMATCH"):
            lot_net.evaluate(qs, [reading(area="19.1", volume="3.82")])

    def test_position_required_even_if_boq_ignores_opening(self):
        for position in (None, {}, dict(x_mm=2000), dict(x_mm=2000, y_mm=False)):
            qs = sample("none", None)
            qs["walls"][0]["openings"][-1]["position"] = position
            with self.subTest(position=position), self.assertRaises(ValueError):
                lot_net.evaluate(qs, [reading()])
        qs = sample("none", None)
        del qs["walls"][0]["openings"][-1]["position"]
        with self.assertRaises(ValueError):
            lot_net.evaluate(qs, [reading()])

    def test_original_qs_validation_rejects_duplicates_overlap_and_invalid_rule(self):
        qs = sample()
        wall = qs["walls"][0]
        with self.assertRaisesRegex(ValueError, "DUPLICATE_WALL"):
            lot_net.evaluate(dict(qs, walls=[wall, wall]), [reading()])
        with self.assertRaisesRegex(ValueError, "UNUSED_THRESHOLD"):
            lot_net.evaluate(dict(qs, deduction=dict(mode="none", threshold_m2="0.25")), [reading()])
        wall["openings"][-1]["opening_id"] = "d1"
        with self.assertRaisesRegex(ValueError, "DUPLICATE_OPENING"):
            lot_net.evaluate(qs, [reading()])
        wall["openings"][-1].update(opening_id="V1", position=dict(x_mm=0, y_mm=0))
        with self.assertRaisesRegex(ValueError, "OPENING_OVERLAP"):
            lot_net.evaluate(qs, [reading()])

    def test_output_schema_is_bounded_closed_and_requires_plain_compact_strings(self):
        row, = self.checked(sample(), [reading()])
        for result in ([], [row] * 65, [dict(row, extra=True)], [dict(row, deducted_ids=[1])]):
            self.assertFalse(self.outputs.is_valid(result))
        for field in row:
            self.assertFalse(self.outputs.is_valid([{k: v for k, v in row.items() if k != field}]))
        for value in ("0.350", "0.0", "00", "3.5E-1", "0.35\n", "-1", 0.35, None):
            self.assertFalse(self.outputs.is_valid([dict(row, difference_m2=value)]))
