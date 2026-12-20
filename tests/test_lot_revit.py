"""Offline lot checks using the two public wall snapshots and their replayed QS input."""
from copy import deepcopy
import unittest

from jsonschema import Draft202012Validator

from examples.field.replay import replay
from servers import revit_check_tool
from servers.lot_revit import snapshots_schema, verify


class LotRevit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records = replay()
        cls.samples = [records[key]["input"] for key in ("revit-1738", "revit-1740")]
        cls.quantity_input = records["walls-qs"]["input"]

    def setUp(self):
        self.snapshots = deepcopy(self.samples)
        self.qs = deepcopy(self.quantity_input)

    def assert_rejected(self, code):
        before = deepcopy((self.snapshots, self.qs))
        with self.assertRaisesRegex(ValueError, f"^{code}$"):
            verify(self.snapshots, self.qs)
        self.assertEqual((self.snapshots, self.qs), before)

    def test_schema_reuses_closed_single_wall_contract(self):
        schema = snapshots_schema()
        Draft202012Validator.check_schema(schema)
        self.assertEqual(schema["items"], revit_check_tool.spec()["inputSchema"])
        validator = Draft202012Validator(schema)
        validator.validate(self.snapshots)
        for invalid in (None, self.samples[0], [], self.samples * 33):
            self.assertFalse(validator.is_valid(invalid))
            self.snapshots = invalid
            self.assert_rejected("LOT_REVIT_INVALID_BATCH")
        self.snapshots = [dict(self.samples[0], qs_ready=True), self.samples[1]]
        self.assertFalse(validator.is_valid(self.snapshots))
        self.assert_rejected("INVALID_WALL_SNAPSHOT")

    def test_replay_and_independent_orders(self):
        self.assertEqual([row["thickness_mm"] for row in self.qs["walls"]], [138.5, 200])
        self.assertEqual(verify(self.snapshots, self.qs), ["301587", "301588"])
        self.snapshots.reverse()
        self.assertEqual(verify(self.snapshots, self.qs), ["301587", "301588"])
        self.qs["walls"].reverse()
        self.assertEqual(verify(self.samples, self.qs), ["301588", "301587"])

    def test_one_wall_with_separate_boq_and_opening_is_unchanged(self):
        self.snapshots.pop()
        self.qs["walls"].pop()
        wall = self.qs["walls"][0]
        wall["boq"] = dict(item_code="VACH.1385", unit="m2")
        wall["openings"] = [dict(opening_id="O1", width_mm=900, height_mm=2100,
                                 position=dict(x_mm=100, y_mm=0))]
        before = deepcopy((self.snapshots, self.qs))
        self.assertEqual(verify(self.snapshots, self.qs), ["301587"])
        self.assertEqual((self.snapshots, self.qs), before)

    def test_limit_and_exact_large_element_ids(self):
        self.snapshots, self.qs["walls"] = [], []
        ids = []
        for index in range(64):
            element_id = 2**63 - 1 - index
            snapshot = deepcopy(self.samples[0])
            snapshot["expected"]["element_id"] = snapshot["details"]["elementId"] = element_id
            self.snapshots.append(snapshot)
            ids.append(str(element_id))
            self.qs["walls"].append(dict(self.quantity_input["walls"][0], wall_id=str(element_id)))
        self.snapshots.reverse()
        Draft202012Validator(snapshots_schema()).validate(self.snapshots)
        self.assertEqual(verify(self.snapshots, self.qs), ids)
        self.snapshots.append(self.snapshots[0])
        self.assert_rejected("LOT_REVIT_INVALID_BATCH")

    def test_source_and_revision_match_every_snapshot_exactly(self):
        for field in ("source", "revision"):
            with self.subTest(field=field):
                self.snapshots[1] = dict(self.samples[1], **{field: self.qs[field].lower()})
                self.assert_rejected(f"LOT_REVIT_{field.upper()}_MISMATCH")

    def test_expected_and_observed_ids_must_agree(self):
        for section, key in (("expected", "element_id"), ("details", "elementId")):
            with self.subTest(section=section):
                self.snapshots = deepcopy(self.samples)
                self.snapshots[1][section][key] = 301589
                self.assert_rejected("LOT_REVIT_ID_MISMATCH")

    def test_lot_requires_expected_width_even_when_single_wall_is_ready(self):
        self.snapshots[0]["expected"]["thickness_mm"] = None
        self.assertTrue(revit_check_tool.run(self.snapshots[0])["qs_ready"])
        self.assert_rejected("LOT_REVIT_EXPECTED_THICKNESS_REQUIRED")
        del self.snapshots[0]["expected"]["thickness_mm"]
        self.assert_rejected("INVALID_WALL_SNAPSHOT")

    def test_width_must_be_measured_for_the_correct_type(self):
        width = self.samples[1]["thickness"]
        for value in (None, dict(width, typeId=1738), dict(width, canonicalValue=199.999)):
            with self.subTest(value=value):
                self.snapshots[1]["thickness"] = value
                self.assert_rejected("LOT_REVIT_NOT_QS_READY")

    def test_rechecks_geometry_on_second_wall(self):
        self.snapshots[1]["details"]["boundingBox"]["max"]["x"] = 100
        self.assert_rejected("LOT_REVIT_NOT_QS_READY")

    def test_duplicate_on_either_side_even_with_equal_row_counts(self):
        self.snapshots[1] = deepcopy(self.snapshots[0])
        self.assert_rejected("LOT_REVIT_DUPLICATE_ID")
        self.snapshots = deepcopy(self.samples)
        self.qs["walls"][1]["wall_id"] = "301587"
        self.assert_rejected("DUPLICATE_WALL")

    def test_missing_and_extra_snapshots(self):
        self.snapshots.pop()
        self.assert_rejected("LOT_REVIT_MISSING_WALL")
        self.snapshots = deepcopy(self.samples)
        self.qs["walls"].pop()
        self.assert_rejected("LOT_REVIT_EXTRA_WALL")

    def test_no_id_normalization_or_positional_matching(self):
        for wall_id in ("0301587", "301589"):
            with self.subTest(wall_id=wall_id):
                self.qs["walls"][0]["wall_id"] = wall_id
                self.assert_rejected("LOT_REVIT_MISSING_WALL")
        self.qs["walls"][0]["wall_id"], self.qs["walls"][1]["wall_id"] = "301588", "301587"
        self.assert_rejected("LOT_REVIT_THICKNESS_MM_MISMATCH")

    def test_manual_dimension_changes_or_multipliers(self):
        for key, value in (("height_mm", 2999), ("length_mm", 4801), ("thickness_mm", 138.501),
                           ("thickness_mm", 139), ("count", 2)):
            with self.subTest(key=key, value=value):
                self.qs = deepcopy(self.quantity_input)
                self.qs["walls"][0][key] = value
                self.assert_rejected(f"LOT_REVIT_{key.upper()}_MISMATCH")

    def test_qs_input_types_cannot_bypass_numeric_equality(self):
        for key, value in (("count", True), ("count", 1.0), ("length_mm", 4800.0)):
            with self.subTest(key=key, value=value):
                self.qs = deepcopy(self.quantity_input)
                self.qs["walls"][0][key] = value
                self.assert_rejected("BAD_INTEGER")
        self.qs = deepcopy(self.quantity_input)
        self.qs["walls"][0]["wall_id"] = 301587
        self.assert_rejected("BAD_CODE")
