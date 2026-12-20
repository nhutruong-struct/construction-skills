"""Synthetic wall lots only. No connection to a model is required."""
from copy import deepcopy
import unittest

from jsonschema import Draft202012Validator as Schema

from servers.lot_inserts import inserts_schema, verify


def wall(host, *openings):
    return dict(wall_id=host, length_mm=4000, height_mm=3000, thickness_mm=200,
                count=1, openings=list(openings), boq=None)


def measurement(host, count, area, volume):
    return dict(wall_id=host, opening_count=count, area_m2=area, volume_m3=volume)


class LotInserts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = Schema(inserts_schema())

    def setUp(self):
        door = dict(opening_id="101", width_mm=1000, height_mm=2100, position=dict(x_mm=0, y_mm=0))
        cut = dict(opening_id="102", width_mm=600, height_mm=500, position=dict(x_mm=1000, y_mm=1200))
        self.walls = [wall("11", door, cut), wall("22", dict(door, opening_id="201")), wall("33")]
        self.qs = dict(source="DEMO", revision="R1", deduction=dict(mode="all", threshold_m2=None),
                       walls=self.walls, previous_boq=None)
        self.rows = [
            dict(host_id="22", insert_id="201", kind="door", width_mm=1000, height_mm=2100,
                 x_mm=0, y_mm=0),
            dict(host_id="11", insert_id="102", kind="opening", width_mm=600, height_mm=500,
                 x_mm=1000, y_mm=1200),
            dict(host_id="11", insert_id="101", kind="door", width_mm=1000, height_mm=2100,
                 x_mm=0, y_mm=0),
        ]
        self.measured = [measurement("33", 0, "12", "2.4"), measurement("11", 2, "9.6", "1.92"),
                         measurement("22", 1, "9.9", "1.98")]

    def rejected(self, code):
        with self.assertRaisesRegex(ValueError, f"^{code}$"):
            verify(self.rows, self.qs, self.measured)

    def test_unordered_mixed_lot_preserves_inputs(self):
        Schema.check_schema(self.schema.schema)
        self.schema.validate(self.rows)
        before = deepcopy((self.rows, self.qs, self.measured))
        self.assertIsNone(verify(self.rows, self.qs, self.measured))
        self.assertEqual((self.rows, self.qs, self.measured), before)
        self.walls[0]["openings"].reverse()
        self.walls.reverse()
        self.assertIsNone(verify(self.rows, self.qs, self.measured))

    def test_one_insert_and_distinct_large_revit_ids(self):
        host, key = str(2**63 - 1), str(2**63 - 2)
        self.rows = [dict(self.rows[0], host_id=host, insert_id=key)]
        self.qs["walls"] = [wall(host, dict(self.walls[1]["openings"][0], opening_id=key))]
        self.measured = [dict(self.measured[2], wall_id=host)]
        self.schema.validate(self.rows)
        self.assertIsNone(verify(self.rows, self.qs, self.measured))

    def test_full_batch_of_256_touching_cuts(self):
        self.rows, self.measured = [], []
        self.walls.clear()
        for i in range(8):
            host = str(i + 1)
            openings = []
            for j in range(32):
                key = str(1000 + 32 * i + j)
                openings.append(dict(opening_id=key, width_mm=100, height_mm=100,
                                     position=dict(x_mm=j * 100, y_mm=0)))
                self.rows.append(dict(host_id=host, insert_id=key, kind="opening", width_mm=100,
                                      height_mm=100, x_mm=j * 100, y_mm=0))
            self.walls.append(wall(host, *openings))
            self.measured.append(measurement(host, 32, "11.68", "2.336"))
        self.schema.validate(self.rows)
        self.assertIsNone(verify(self.rows, self.qs, self.measured))
        self.rows.append(dict(self.rows[-1], insert_id="9999"))
        self.assertFalse(self.schema.is_valid(self.rows))
        self.rejected("LOT_INVALID_INSERT_BATCH")

    def test_batch_and_closed_rows(self):
        for value in (None, [], {}, tuple(self.rows)):
            with self.subTest(batch=value):
                self.assertFalse(self.schema.is_valid(value))
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_INSERT_BATCH"):
                    verify(value, self.qs, self.measured)
        row = self.rows[0]
        partial = [{k: v for k, v in row.items() if k != field} for field in row]
        for value in [None, [], dict(row, extra=True), *partial]:
            with self.subTest(row=value):
                self.rows[0] = value
                self.assertFalse(self.schema.is_valid(self.rows))
                self.rejected("LOT_INVALID_INSERT_ROW")

    def test_ids_are_canonical_positive_ascii_strings(self):
        original = self.rows[0]
        for field in ("insert_id", "host_id"):
            for bad in ("", "0", "01", "-1", "+1", "1.0", " 1", "1\n", "１", "W1", "1" * 20,
                        1, True, [], None):
                with self.subTest(field=field, bad=bad):
                    self.rows[0] = dict(original, **{field: bad})
                    self.assertFalse(self.schema.is_valid(self.rows))
                    self.rejected("LOT_INVALID_" + field.upper())

    def test_kind_must_be_door_or_opening(self):
        for value in ("window", "Door", "opening ", None, []):
            with self.subTest(kind=value):
                self.rows[0]["kind"] = value
                self.assertFalse(self.schema.is_valid(self.rows))
                self.rejected("LOT_INVALID_INSERT_KIND")

    def test_strict_integer_dimensions_and_coordinates(self):
        original = self.rows[0]
        for field, minimum, maximum in (("width_mm", 1, 1_000_000), ("height_mm", 1, 100_000),
                                        ("x_mm", 0, 1_000_000), ("y_mm", 0, 100_000)):
            for value in (minimum - 1, maximum + 1, False, True, "1", 1.5, None):
                with self.subTest(field=field, value=value):
                    self.rows[0] = dict(original, **{field: value})
                    self.assertFalse(self.schema.is_valid(self.rows))
                    self.rejected("LOT_INVALID_INSERT_" + field.upper())
            self.rows[0] = dict(original, **{field: float(original[field])})
            self.rejected("LOT_INVALID_INSERT_" + field.upper())

    def test_full_qs_required_and_every_wall_has_count_one(self):
        for row in self.walls:
            row["count"] = 2
            self.rejected("LOT_REVIT_COUNT_MISMATCH")
            row["count"] = 1
        self.walls[0]["count"] = True
        self.rejected("BAD_INTEGER")
        self.qs.pop("revision")
        self.rejected("BAD_FIELDS")

    def test_measurement_wall_set_includes_solid_walls_once(self):
        solid = self.measured.pop(0)
        self.rejected("LOT_MISSING_MEASUREMENT")
        self.measured.extend([solid, dict(solid, wall_id="44")])
        self.rejected("LOT_EXTRA_MEASUREMENT")
        self.measured[-1] = solid
        self.rejected("LOT_DUPLICATE_MEASUREMENT")
        self.measured.pop()
        self.walls[2]["wall_id"] = solid["wall_id"] = "033"
        self.rejected("LOT_INVALID_MEASUREMENTS")

    def test_measurement_schema_and_integer_count(self):
        row = self.measured[2]
        for changes in (dict(extra=1), dict(volume_m3="0"), dict(area_m2="NaN"),
                        dict(opening_count=True), dict(opening_count=-1)):
            with self.subTest(changes=changes):
                self.measured[2] = dict(row, **changes)
                self.rejected("LOT_INVALID_MEASUREMENTS")
        self.measured[2] = dict(row, opening_count=1.0)
        self.rejected("LOT_INVALID_OPENING_COUNT")

    def test_matching_total_cannot_hide_wrong_count_on_a_host(self):
        self.measured[1]["opening_count"] = 1
        self.measured[0]["opening_count"] = 1
        self.rejected("LOT_OPENING_COUNT_MISMATCH")

    def test_unknown_and_swapped_hosts_even_with_identical_doors(self):
        self.rows[0]["host_id"] = "44"
        self.rejected("LOT_UNKNOWN_INSERT_HOST")
        self.rows[0]["host_id"], self.rows[2]["host_id"] = "11", "22"
        self.rejected("LOT_INSERT_HOST_MISMATCH")

    def test_insert_ids_are_unique_across_hosts_and_disjoint_from_all_walls(self):
        self.rows[0]["insert_id"] = "101"
        self.rejected("LOT_DUPLICATE_INSERT_ID")
        for key in ("11", "22", "33"):
            with self.subTest(key=key):
                self.rows[0]["insert_id"] = self.walls[1]["openings"][0]["opening_id"] = key
                self.rejected("LOT_INSERT_WALL_ID_COLLISION")

    def test_qs_cannot_reuse_an_opening_id_on_another_wall(self):
        self.walls[1]["openings"][0]["opening_id"] = "101"
        self.rejected("LOT_DUPLICATE_OPENING_ID")

    def test_qs_codes_must_also_be_revit_ids(self):
        self.walls[1]["openings"][0]["opening_id"] = "0201"
        self.rejected("LOT_INVALID_OPENING_ID")
        self.walls[1]["openings"][0]["opening_id"] = "201"
        self.walls[2]["wall_id"] = "W33"
        self.rejected("LOT_INVALID_QS_WALL_ID")

    def test_extra_missing_or_substituted_insert(self):
        self.rows.append(dict(self.rows[0], insert_id="202", x_mm=2000))
        self.rejected("LOT_EXTRA_INSERT")
        self.rows.pop()
        self.rows[0]["insert_id"] = "202"
        self.rejected("LOT_MISSING_INSERT")
        self.rows.pop(0)
        self.rejected("LOT_MISSING_INSERT")

    def test_undeducted_opening_still_requires_a_position_and_evidence(self):
        self.qs["deduction"] = dict(mode="above", threshold_m2="0.3")
        self.assertIsNone(verify(self.rows, self.qs, self.measured))
        cut = self.walls[0]["openings"][1]
        cut["position"] = None
        self.rejected("LOT_OPENING_POSITION_REQUIRED")
        cut.pop("position")
        self.rejected("BAD_FIELDS")

    def test_one_millimetre_difference_in_any_field_fails(self):
        original = self.rows[1]
        for field in ("width_mm", "height_mm", "x_mm", "y_mm"):
            with self.subTest(field=field):
                self.rows[1] = dict(original, **{field: original[field] + 1})
                self.rejected("LOT_INSERT_" + field.upper() + "_MISMATCH")

    def test_both_sources_agree_but_cuts_overlap_or_exceed_wall(self):
        for x, y, error in ((999, 2099, "OPENING_OVERLAP"), (3401, 0, "OUTSIDE_WALL"),
                            (0, 2501, "OUTSIDE_WALL")):
            with self.subTest(x=x, y=y):
                position = dict(x_mm=x, y_mm=y)
                self.rows[1].update(position)
                self.walls[0]["openings"][1]["position"] = position
                self.rejected(error)
