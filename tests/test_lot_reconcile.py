"""Offline reconciliation of supplied measurements, including the public priced lot."""
from copy import deepcopy
from decimal import Decimal, localcontext
import unittest

from jsonschema import Draft202012Validator as Schema

from examples.lots.generate import case_for
from servers.lot_reconcile import measurements_schema, verify


def measurement(wall="1", area="10", volume="2"):
    return dict(wall_id=wall, area_m2=area, volume_m3=volume, opening_count=0)


def quantity(wall="1", area="10", volume="2"):
    return dict(wall_id=wall, net_m2=area, net_m3=volume, unlocated_count=0)


class LotReconcile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema(measurements_schema())
        cls.priced = case_for("priced")["output"]["quantities"]

    def test_schema_requires_exact_fields_and_positive_decimals(self):
        Schema.check_schema(self.schema.schema)
        row = measurement("123", "0.000000000001", "1.000000000000")
        self.schema.validate([row])
        for field in row:
            with self.subTest(field=field):
                self.assertFalse(self.schema.is_valid([{k: v for k, v in row.items() if k != field}]))
        self.assertFalse(self.schema.is_valid([dict(row, extra=True)]))
        for count in (-1, False, "0", 0.5):
            with self.subTest(count=count):
                self.assertFalse(self.schema.is_valid([dict(row, opening_count=count)]))

    def test_priced_lot_joins_by_id_and_preserves_both_inputs(self):
        rows = [measurement("301588", "14.400", "2.8800"),
                measurement("301587", "14.4", "1.9944")]
        self.schema.validate(rows)
        before = deepcopy((rows, self.priced))
        self.assertIsNone(verify(rows, self.priced))
        self.assertEqual((rows, self.priced), before)

    def test_swapped_volumes_with_unchanged_total_fail(self):
        rows = [measurement("301587", "14.4", "2.88"),
                measurement("301588", "14.4", "1.9944")]
        with self.assertRaisesRegex(ValueError, "^LOT_VOLUME_MISMATCH$"):
            verify(rows, self.priced)

    def test_batch_boundaries(self):
        rows = [measurement(str(i)) for i in range(1, 66)]
        lot = [quantity(str(i)) for i in range(1, 66)]
        for size in (1, 64):
            self.schema.validate(rows[:size])
            self.assertIsNone(verify(rows[:size], lot[:size]))
        for size in (0, 65):
            self.assertFalse(self.schema.is_valid(rows[:size]))
            with self.assertRaisesRegex(ValueError, "LOT_INVALID_MEASUREMENT_BATCH"):
                verify(rows[:size], lot[:1])
            with self.assertRaisesRegex(ValueError, "LOT_INVALID_QUANTITY_BATCH"):
                verify(rows[:1], lot[:size])

    def test_malformed_batches_and_rows_on_both_sides(self):
        for bad in (None, False, "1", {}, (measurement(),), [None], [[]], [{}],
                    [dict(measurement(), extra=1)], [dict(quantity(), extra=1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    verify(bad, [quantity()])
                with self.assertRaises(ValueError):
                    verify([measurement()], bad)
        for row in (measurement(), quantity()):
            for field in row:
                partial = {k: v for k, v in row.items() if k != field}
                with self.subTest(field=field), self.assertRaises(ValueError):
                    if "area_m2" in row:
                        verify([partial], [quantity()])
                    else:
                        verify([measurement()], [partial])

    def test_missing_extra_and_replaced_wall_ids(self):
        rows = [measurement(), measurement("2")]
        lot = [quantity(), quantity("2")]
        with self.assertRaisesRegex(ValueError, "LOT_MISSING_MEASUREMENT"):
            verify(rows[:1], lot)
        with self.assertRaisesRegex(ValueError, "LOT_EXTRA_MEASUREMENT"):
            verify(rows, lot[:1])
        with self.assertRaisesRegex(ValueError, "LOT_MISSING_MEASUREMENT"):
            verify([measurement(), measurement("3")], lot)

    def test_duplicate_on_either_side_cannot_overwrite_a_line(self):
        with self.assertRaisesRegex(ValueError, "LOT_DUPLICATE_MEASUREMENT"):
            verify([measurement(area="1"), measurement()], [quantity()])
        with self.assertRaisesRegex(ValueError, "LOT_DUPLICATE_QUANTITY"):
            verify([measurement()], [quantity(volume="1"), quantity()])

    def test_only_positive_ascii_id_strings(self):
        for bad in ("", "0", "01", "-1", "+1", "1.0", "１", "1\n", " 1", "W1", "9" * 49,
                    1, True, None, [], {}):
            with self.subTest(bad=bad):
                self.assertFalse(self.schema.is_valid([measurement(bad)]))
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_MEASUREMENT_WALL_ID"):
                    verify([measurement(bad)], [quantity()])
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_QUANTITY_WALL_ID"):
                    verify([measurement()], [quantity(bad)])

    def test_reject_invalid_decimals_even_if_both_values_look_equal(self):
        for bad in ("", "0", "0.000", "-0", "-1", "+1", ".5", "1.", "1,2", "1e2",
                    "NaN", "Infinity", "1_0", "１２", " 1", "1 ", "1\n", "1.0000000000000",
                    "9" * 13, True, False, -1, 1.0, float("nan"), float("inf"), Decimal("1"), None, [], {}):
            for api, net in (("area_m2", "net_m2"), ("volume_m3", "net_m3")):
                with self.subTest(bad=bad, field=api):
                    row = dict(measurement(), **{api: bad})
                    line = dict(quantity(), **{net: bad})
                    self.assertFalse(self.schema.is_valid([row]))
                    with self.assertRaisesRegex(ValueError, "LOT_INVALID_" + api.upper()):
                        verify([row], [line])
                    with self.assertRaisesRegex(ValueError, "LOT_INVALID_" + net.upper()):
                        verify([measurement()], [line])

    def test_counts_must_be_nonnegative_integers_even_when_equal_to_zero(self):
        for bad in (-1, 0.0, False, True, "0", None, float("nan"), {}, []):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_OPENING_COUNT"):
                    verify([dict(measurement(), opening_count=bad)], [quantity()])
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_UNLOCATED_COUNT"):
                    verify([measurement()], [dict(quantity(), unlocated_count=bad)])

    def test_openings_or_unlocated_counts_block_even_matching_values(self):
        rows = [dict(measurement(), opening_count=1)]
        self.schema.validate(rows)
        with self.assertRaisesRegex(ValueError, "LOT_NONZERO_OPENING_COUNT"):
            verify(rows, [quantity()])
        with self.assertRaisesRegex(ValueError, "LOT_NONZERO_UNLOCATED_COUNT"):
            verify([measurement()], [dict(quantity(), unlocated_count=2)])

    def test_absolute_tolerance_includes_both_limits_for_both_units(self):
        for area in ("9.999999", "10.000001000000"):
            for volume in ("1.999999", "2.000001"):
                with self.subTest(area=area, volume=volume):
                    self.assertIsNone(verify([measurement(area=area, volume=volume)], [quantity()]))

    def test_one_trillionth_beyond_either_limit_fails_even_at_low_precision(self):
        with localcontext(prec=2):
            for area in ("9.999998999999", "10.000001000001"):
                with self.assertRaisesRegex(ValueError, "^LOT_AREA_MISMATCH$"):
                    verify([measurement(area=area)], [quantity()])
            for volume in ("1.999998999999", "2.000001000001"):
                with self.assertRaisesRegex(ValueError, "^LOT_VOLUME_MISMATCH$"):
                    verify([measurement(volume=volume)], [quantity()])

    def test_absolute_tolerance_does_not_scale_with_quantity(self):
        small, large = "0.000000000001", "999999999999.123456789012"
        lot = [quantity(area=small, volume=large)]
        self.assertIsNone(verify([measurement(area="0.000001000001", volume=large)], lot))
        with self.assertRaisesRegex(ValueError, "LOT_VOLUME_MISMATCH"):
            verify([measurement(area=small, volume="999999999999.123457789013")], lot)
