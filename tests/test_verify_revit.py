"""Synthetic RevitBridge readbacks. No running Autodesk application is needed."""
from copy import deepcopy
from decimal import localcontext
import json
import unittest

from servers import qs_wall_boq
from servers.verify_revit import review


class VerifyRevit(unittest.TestCase):
    def setUp(self):
        self.expected = dict(element_id=101, type_id=42, level_id=7, length_mm=5000,
                             height_mm=3000, level_name="L1", type_name="Demo 200")
        self.details = dict(
            elementId=101, category="Walls", categoryId=-2000011, typeId=42,
            typeName="Demo 200", levelId=7, levelName="L1",
            location=dict(type="curve", unit="mm", length=5000.0,
                          start=dict(x=10, y=20, z=4800.1), end=dict(x=3010, y=4020, z=4800.1)),
            boundingBox=dict(unit="mm", min=dict(x=-70, y=-40, z=4800.1),
                             max=dict(x=3090, y=4080, z=7800.1)))
        self.params = dict(
            elementId=101, category="Walls", typeId=42, name="Demo 200", found=True,
            parameters=[
                dict(builtInParameter="WALL_BASE_CONSTRAINT", rawValue=7,
                     referencedElement=dict(elementId=7, name="L1")),
                dict(builtInParameter="CURVE_ELEM_LENGTH", canonicalValue=5000,
                     canonicalUnit="mm", rawValue=16.404199, displayValue="5 m"),
                dict(builtInParameter="WALL_USER_HEIGHT_PARAM", canonicalValue=3000.0,
                     canonicalUnit="mm", hasValue=True),
                dict(builtInParameter="WALL_HEIGHT_TYPE", rawValue=-1),
            ])
        self.width = dict(typeId=42, canonicalUnit="mm", canonicalValue=200.0)
        self.wall_type = dict(typeId=42, typeName="Demo 200", category="Walls",
                              sourceElementIds=[101], parameters=[
                                  dict(name="Width", canonicalUnit="mm", canonicalValue=200)
                              ])

    def blocked(self, out, issue):
        self.assertFalse(out["ok"])
        self.assertIn(issue, out["issues"])
        self.assertFalse(out["qs_ready"])
        self.assertIsNone(out["qs_wall"])
        self.assertFalse(out["write_allowed"])
        json.dumps(out, allow_nan=False)

    def test_diagonal_wall_and_nonzero_base_to_qs(self):
        out = review(self.expected, self.details, thickness=self.width)
        self.assertTrue(out["ok"] and out["wall_ok"] and out["qs_ready"])
        self.assertFalse(out["write_allowed"])
        self.assertEqual(out["issues"], [])
        self.assertEqual(out["actual"], dict(self.expected, thickness_mm=200))
        self.assertEqual(out["qs_wall"], dict(wall_id="101", count=1, length_mm=5000,
                                              height_mm=3000, thickness_mm=200,
                                              openings=[], boq=None))
        result = qs_wall_boq.run(dict(source="DEMO", revision="R01", walls=[out["qs_wall"]],
                                      deduction=dict(mode="none", threshold_m2=None),
                                      previous_boq=None))
        self.assertEqual(result["unmapped"], ["101"])
        self.assertEqual((out["gross_m2"], out["gross_m3"]), ("15", "3"))
        for key in ("gross_m2", "gross_m3"):
            self.assertEqual(result["lines"][0][key], out[key])

    def test_parameters_alone_use_builtins_and_canonical_numbers(self):
        self.params["parameters"].append(dict(name="Length", canonicalUnit="mm", canonicalValue=1))
        self.params["parameters"].reverse()
        out = review(self.expected, parameters=[self.params], thickness=self.width)
        self.assertTrue(out["ok"])
        self.assertEqual(out["actual"], dict(self.expected, thickness_mm=200))

    def test_complete_envelopes_pure_and_repeatable(self):
        args = dict(expected=self.expected,
                    details=dict(requested=1, returned=1, errors=[], elements=[self.details]),
                    parameters=dict(requested=1, found=1, missing=0, elements=[self.params]),
                    thickness=dict(count=1, types=[self.wall_type], missingTypeIds=[]))
        original = deepcopy(args)
        out = review(**args)
        self.assertTrue(out["ok"])
        self.assertEqual(set(out["readings"]), {"details", "parameters"})
        self.assertEqual(out, json.loads(json.dumps(review(**args), allow_nan=False)))
        self.assertEqual(args, original)

    def test_type_width_138_5_is_neither_nominal_138_nor_display_139(self):
        # Reproduce the reported precision case with synthetic IDs and geometry.
        name = "Interior - 138mm Partition (1-hr)"
        self.expected.update(type_name=name, thickness_mm=138.5)
        self.details.update(typeName=name)
        self.wall_type.update(typeName=name)
        self.wall_type["parameters"][0].update(canonicalValue=138.5, display="139")
        with localcontext() as ctx:
            ctx.prec = 2
            out = review(self.expected, self.details, thickness=dict(types=[self.wall_type]))
        self.assertTrue(out["qs_ready"])
        self.assertEqual(out["qs_wall"]["thickness_mm"], 138.5)
        self.assertTrue(out["wall_ok"])
        self.assertEqual(out["actual"]["thickness_mm"], 138.5)
        self.assertEqual((out["gross_m2"], out["gross_m3"]), ("15", "2.0775"))

    def test_no_inference_from_name_box_or_expected_thickness(self):
        self.expected.update(thickness_mm=200)
        out = review(self.expected, self.details)
        self.blocked(out, "thickness.missing")
        self.assertTrue(out["wall_ok"])
        self.assertNotIn("thickness_mm", out["actual"])
        self.assertEqual(out["gross_m2"], "15")
        self.assertIsNone(out["gross_m3"])

    def test_expected_thickness_is_checked_against_measurement(self):
        self.expected.update(thickness_mm=138)
        out = review(self.expected, self.details, thickness=self.width)
        self.blocked(out, "thickness.mismatch")
        self.assertEqual(out["actual"]["thickness_mm"], 200)
        self.assertIsNone(out["gross_m3"])

    def test_width_must_be_a_unique_mm_value_for_the_right_type(self):
        for changes, issue in [
            (dict(typeId=43), "type_id"),
            (dict(typeName="Other"), "type_name"),
            (dict(sourceElementIds=[201]), "element_id"),
            (dict(parameters=[]), "Width.missing"),
            (dict(parameters=self.wall_type["parameters"] * 2), "Width.duplicate"),
            (dict(parameters=[dict(name="Width", display="200")]), "value.unit"),
        ]:
            with self.subTest(issue=issue):
                width = dict(self.wall_type, **changes)
                self.blocked(review(self.expected, self.details, thickness=width), "thickness." + issue)

    def test_missing_or_failed_envelopes_do_not_yield_rows(self):
        self.blocked(review(self.expected, thickness=self.width), "wall.missing")
        for partial, issue in [
            (dict(errors=[dict(elementId=101)]), "incomplete"), (dict(truncated=True), "incomplete"),
            (dict(success=False), "incomplete"), (dict(requested=2), "count"),
            (dict(elements=[]), "count"), (dict(elements=[self.details] * 2), "count"),
        ]:
            with self.subTest(issue=issue):
                data = {"elements": [self.details], **partial}
                self.blocked(review(self.expected, data, thickness=self.width), "details." + issue)

    def test_pending_or_filtered_readback_does_not_confirm_a_wall(self):
        for flag in (dict(_operation=dict(complete=False)),
                     dict(_operation=dict(execution="interrupted_unknown")),
                     dict(includeReadOnly=False)):
            data = dict(elements=[self.params], **flag)
            self.blocked(review(self.expected, self.details, data, self.width), "parameters.incomplete")

    def test_reject_contradictory_parameter_storage_types(self):
        for index, storage, issue in [(0, "Double", "level_reference"),
                                      (1, "String", "length_mm.storage"),
                                      (2, "Integer", "height_mm.storage")]:
            row = deepcopy(self.params)
            row["parameters"][index]["storageType"] = storage
            self.blocked(review(self.expected, parameters=row, thickness=self.width),
                         "parameters." + issue)

    def test_expected_fields_are_checked(self):
        for key in ("element_id", "level_id", "type_id", "length_mm", "height_mm"):
            expected = self.expected.copy()
            del expected[key]
            self.blocked(review(expected, self.details, thickness=self.width), "expected." + key)
        for key, value in (("type_id", True), ("length_mm", -1), ("level_name", ""),
                           ("unit", "m"), ("thickness_mm", float("inf"))):
            expected = {**self.expected, key: value}
            self.blocked(review(expected, self.details, thickness=self.width), "expected." + key)

    def test_exact_identity_and_names(self):
        for key in ("element_id", "level_id", "type_id", "level_name", "type_name"):
            with self.subTest(key=key):
                wrong = {**self.expected, key: 999 if key.endswith("_id") else "Other"}
                for source, data in (("details", self.details), ("parameters", self.params)):
                    out = review(wrong, thickness=self.width, **{source: data})
                    self.blocked(out, f"{source}.{key}.mismatch")
                    self.assertFalse(out["wall_ok"])
                    self.assertEqual(out["actual"][key], self.expected[key])

    def test_real_dimensions_retained_on_disagreement_with_assignment(self):
        expected = dict(self.expected, length_mm=5001, height_mm=2999)
        out = review(expected, self.details, thickness=self.width)
        self.blocked(out, "details.length_mm.mismatch")
        self.assertIn("details.height_mm.mismatch", out["issues"])
        self.assertEqual((out["actual"]["length_mm"], out["actual"]["height_mm"]), (5000, 3000))

    def test_conflicting_sources_block_even_when_one_is_correct(self):
        self.params["parameters"][2]["canonicalValue"] = 3001
        out = review(self.expected, self.details, self.params, self.width)
        self.blocked(out, "conflict.height_mm")
        self.assertEqual(out["readings"]["details"]["height_mm"], 3000)
        self.assertEqual(out["readings"]["parameters"]["height_mm"], 3001)
        self.assertIsNone(out["gross_m2"])

    def test_details_require_both_mm_units_and_positive_height(self):
        for obj, key, bad, issue in (
            ("location", "unit", "ft", "location.unit"),
            ("location", "length", None, "length_mm"),
            ("boundingBox", "unit", None, "boundingBox.unit"),
            ("boundingBox", "max", {}, "boundingBox.z"),
            ("boundingBox", "min", dict(z=8000), "height_mm"),
        ):
            with self.subTest(issue=issue):
                row = deepcopy(self.details)
                row[obj][key] = bad
                self.blocked(review(self.expected, row, thickness=self.width), "details." + issue)

    def test_curve_endpoints_are_cross_checked(self):
        for end in (None, dict(x=3010, y=4000, z=4800.1), dict(x=3010, y=4020, z=4801.1)):
            self.details["location"]["end"] = end
            issue = "endpoints" if end is None else "axis_not_straight_or_horizontal"
            self.blocked(review(self.expected, self.details, thickness=self.width), "details." + issue)

    def test_rotated_axis_must_fit_all_four_edges_in_both_directions(self):
        axis = self.details["location"]
        axis["start"]["y"], axis["end"]["y"] = 4020, 20
        for left, right in (("start", "end"), ("end", "start")):
            self.assertTrue(review(self.expected, self.details, thickness=self.width)["qs_ready"])
            for edge, key, value, point in (
                ("min", "x", 10.002, left), ("max", "x", 3009.998, right),
                ("min", "y", 20.002, right), ("max", "y", 4019.998, left),
            ):
                with self.subTest(edge=edge, key=key, point=point):
                    row = deepcopy(self.details)
                    row["boundingBox"][edge][key] = value
                    # Correct parameters must not override contradictory geometry.
                    out = review(self.expected, row, self.params, self.width)
                    self.blocked(out, f"details.boundingBox.{edge}.{key}.excludes_{point}")
                    self.assertFalse(out["wall_ok"])
                    self.assertIsNone(out["gross_m2"])
                    self.assertIsNone(out["gross_m3"])
            axis["start"], axis["end"] = axis["end"], axis["start"]

    def test_xy_rounding_tolerance_is_absolute_and_inclusive(self):
        axis, box = self.details["location"], self.details["boundingBox"]
        axis["start"].update(x=999990000, y=-4020)
        axis["end"].update(x=999993000, y=-20)
        box["min"].update(x=999990000.001, y=-4019.999)
        box["max"].update(x=999992999.999, y=-20.001)
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertTrue(review(self.expected, self.details, thickness=self.width)["qs_ready"])
            box["max"]["x"] = 999992999.998
            self.blocked(review(self.expected, self.details, thickness=self.width),
                         "details.boundingBox.max.x.excludes_end")

    def test_incomplete_geometry_cannot_bypass_xy_checks(self):
        axis = self.details["location"]
        no_points = dict(self.details, location={k: axis[k] for k in ("unit", "type", "length")})
        self.blocked(review(self.expected, no_points, thickness=self.width), "details.endpoints")
        for side in ("min", "max"):
            for key in "xy":
                for bad in (None, True, "0", float("nan"), float("inf"), 10**10):
                    with self.subTest(side=side, key=key, bad=bad):
                        row = deepcopy(self.details)
                        point = row["boundingBox"][side]
                        if bad is None:
                            del point[key]
                        else:
                            point[key] = bad
                        out = review(self.expected, row, thickness=self.width)
                        self.blocked(out, f"details.boundingBox.{side}.{key}")
                        self.assertFalse(out["wall_ok"])

    def test_wrong_category_and_malformed_identifiers(self):
        for key, value, issue in (
            ("category", "Doors", "category"), ("categoryId", -2000023, "category"),
            ("elementId", "101", "element_id"), ("elementId", 2**63, "element_id"),
            ("typeId", 42.0, "type_id"), ("levelId", True, "level_id"),
        ):
            with self.subTest(key=key):
                row = {**self.details, key: value}
                self.blocked(review(self.expected, row, thickness=self.width), "details." + issue)

    def test_optional_names_and_64_bit_id(self):
        expected = dict(element_id=2**40, level_id=7, type_id=42, length_mm=5000, height_mm=3000)
        self.details.update(elementId=2**40, typeName=None, levelName=None)
        out = review(expected, self.details, thickness=self.width)
        self.assertTrue(out["ok"])
        self.assertEqual(out["qs_wall"]["wall_id"], str(2**40))

    def test_parameters_missing_duplicate_or_empty(self):
        for index in range(3):
            for action in ("missing", "duplicate", "empty"):
                row = deepcopy(self.params)
                values = row["parameters"]
                name = values[index]["builtInParameter"]
                if action == "missing":
                    values.pop(index)
                elif action == "duplicate":
                    values.append(values[index])
                else:
                    values[index]["hasValue"] = False
                self.blocked(review(self.expected, self.details, row, self.width),
                             f"parameters.{name}.{action}")

    def test_no_raw_or_display_fallback_for_parameters(self):
        for index, field in ((1, "length_mm"), (2, "height_mm")):
            for change, suffix in [(dict(canonicalUnit="m"), ".unit"),
                                   (dict(canonicalValue=None), "")]:
                row = deepcopy(self.params)
                row["parameters"][index].update(change)
                self.blocked(review(self.expected, parameters=row, thickness=self.width),
                             f"parameters.{field}{suffix}")

    def test_bad_reference_or_incomplete_readback(self):
        for change, issue in [
            (dict(found=False), "not_found"), (dict(parameterCount=3), "incomplete"),
            (dict(parameterErrors=[dict(error="missing")]), "incomplete"),
        ]:
            row = dict(self.params, **change)
            self.blocked(review(self.expected, parameters=row, thickness=self.width),
                         "parameters." + issue)
        self.params["parameters"][0]["referencedElement"]["elementId"] = 8
        self.blocked(review(self.expected, parameters=self.params, thickness=self.width),
                     "parameters.level_reference")

    def test_constrained_or_attached_wall_is_out_of_scope(self):
        self.params["parameters"][-1]["rawValue"] = 9
        self.blocked(review(self.expected, self.details, self.params, self.width),
                     "parameters.constrained_top")
        self.params["parameters"][-1] = dict(builtInParameter="WALL_TOP_IS_ATTACHED", rawValue=1)
        self.blocked(review(self.expected, self.details, self.params, self.width), "parameters.attached")

    def test_invalid_width_is_never_used(self):
        for data, issue in [
            (200, "incomplete"), (dict(self.width, typeId=7), "type_id"),
            (dict(self.width, canonicalUnit="cm"), "value.unit"),
            (dict(types=[self.wall_type], missingTypeIds=[99]), "incomplete"),
        ]:
            self.blocked(review(self.expected, self.details, thickness=data), "thickness." + issue)
        for bad in (True, 0, -1, "200", float("inf"), float("nan"), 10**1000):
            data = dict(self.width, canonicalValue=bad)
            self.blocked(review(self.expected, self.details, thickness=data), "thickness.value")

    def test_qs_bounds_and_fractional_dimensions(self):
        for key, index, value in (("length_mm", 1, 1_000_001), ("height_mm", 2, 100_001),
                                  ("length_mm", 1, 5000.125), ("height_mm", 2, 3000.01)):
            row = deepcopy(self.params)
            row["parameters"][index]["canonicalValue"] = value
            out = review({**self.expected, key: value}, parameters=row, thickness=self.width)
            self.blocked(out, "qs." + key)
            self.assertTrue(out["wall_ok"])
            self.assertEqual(out["actual"][key], value)
        for width in (3001, 5001, 138.5001):
            out = review(self.expected, self.details, thickness=dict(self.width, canonicalValue=width))
            self.blocked(out, "qs.thickness_mm")
