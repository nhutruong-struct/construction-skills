"""Reference, timing and horizontal projection checks on declared, synthetic coordinates."""
from copy import deepcopy
import unittest

from examples.workbench.ground_references import cases, changed_benchmark, landscape, water
from servers.ground_references import review
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31")


def readings(tables):
    return review("R23", HEADER, tables)


def distances(tables):
    return review("R26", HEADER, tables)


class GroundReferences(unittest.TestCase):
    def test_sample_documents_and_links(self):
        for code, spec in cases().items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(role=code, stage=stage):
                    tables, expected = spec[stage]
                    original = encode(tables)
                    result = review(code, HEADER, tables)
                    self.assertEqual(encode(tables), original)
                    errors = []
                    for path, value in expected.items():
                        node = result
                        for part in path.split("."):
                            node = node[int(part)] if part.isdecimal() else node[part]
                        self.assertEqual(node, value, path)
                    for row in result["rows"]:
                        self.assertTrue(row["recipient"] and row["links"])
                        for table, key in row["links"]:
                            self.assertIn(key, {v["id"] for v in tables[table]})
                        if row["outcome"] != "pass":
                            errors.append(row["subject"])
                    self.assertEqual(errors, [spec["key"]] if stage == "invalid" else [])

    def test_new_benchmark_affects_just_its_epoch_and_hole(self):
        before = readings(water())["data"]
        after = readings(changed_benchmark())["data"]
        self.assertEqual([p["water_m"] for p in before["observations"]], [98.8, 98.7, 98.6, 99])
        self.assertEqual([p["water_m"] for p in after["observations"]], [98.81, 98.71, 98.6, 99])
        self.assertEqual([p["delta_m"] for p in after["observations"]], [0.01, 0.01, 0, 0])
        self.assertEqual(after["affected_calculations"], ["FND-01", "FND-02"])
        self.assertEqual(before["observations"][2:], after["observations"][2:])
        self.assertEqual(len(before["series"]), 2)
        self.assertEqual(len(after["series"]), 3)
        self.assertEqual([p["observation_id"] for p in before["series"][0]["points"]],
                         ["OBS-03", "OBS-01", "OBS-02"])

    def test_unknown_benchmark_or_wrong_reference_never_supplies_elevation(self):
        for name, change in (("benchmarks", {"confirmed": False}), ("benchmarks", {"benchmark": "BM3"}),
                             ("heads", {"benchmark_id": "NO-MARK"}), ("heads", {"benchmark_revision": "R02"}),
                             ("heads", {"height_system": "H2"}), ("heads", {"direction": "down"}),
                             ("heads", {"offset": -0.2}), ("heads", {"unit": "ft"})):
            t = water()
            t[name][0].update(change)
            records = readings(t)["data"]["observations"]
            self.assertEqual([p["water_m"] for p in records], [None, None, 98.6, 99], change)
            self.assertIsNone(records[0]["delta_m"])
        t = water()
        t["benchmarks"].pop(0)
        self.assertEqual(readings(t)["summary"]["unresolved"], 2)
        t = water()
        t["benchmarks"][0]["benchmark"] = "BM2"
        self.assertEqual([p["water_m"] for p in readings(t)["data"]["observations"]], [None, None, 98.6, None])

    def test_reading_time_direction_units_and_cutoff(self):
        for change in (dict(depth=True), dict(depth=-1), dict(direction="up"), dict(unit="ft"),
                       dict(observed_at="2026-07-20"), dict(observed_at="2026-07-10T10:00:00+07:00"),
                       dict(observed_at="2026-07-20T08:00:00+08:00"), dict(head_issue="B")):
            t = water()
            t["observations"][0].update(change)
            doc = readings(t)
            self.assertIsNone(doc["rows"][0]["water_m"], change)
            self.assertEqual(doc["summary"]["matched"], 3)
        t = water()
        t["observations"][0].update(depth=1400, unit="mm")
        t["heads"][0].update(offset=200, unit="mm")
        t["foundation"][0].update(water_level=98800, unit="mm")
        self.assertEqual(readings(t)["rows"][0]["water_m"], 98.8)
        self.assertEqual(review("R23", dict(HEADER, as_of="2026-07-19"), t)["summary"]["matched"], 1)

    def test_two_readings_at_one_time_or_a_changed_head(self):
        t = water()
        t["observations"][1]["observed_at"] = t["observations"][0]["observed_at"]
        self.assertEqual(readings(t)["summary"]["unresolved"], 2)
        t = water()
        t["heads"].append(dict(t["heads"][0], id="NEW", head_id="H1-B", head_issue="B"))
        t["observations"][1].update(head_ref="NEW", head_id="H1-B", head_issue="B")
        doc = readings(t)
        self.assertEqual(doc["summary"]["series"], 3)
        self.assertEqual(doc["rows"][1]["water_m"], 98.7)
        self.assertIsNone(doc["rows"][1]["delta_m"])

    def test_receiving_table_needs_correct_epoch_time_and_one_source(self):
        for change in (dict(height_system="OTHER"), dict(observed_at="2026-07-20T14:00:00+07:00"),
                       dict(observation_issue="B"), dict(tube_id="P02"), dict(page=True), dict(confirmed=1)):
            t = water()
            t["foundation"][0].update(change)
            self.assertIsNone(readings(t)["rows"][0]["delta_m"], change)
        t = water()
        t["foundation"].append(dict(t["foundation"][0], id="DUPLICATE"))
        self.assertEqual(readings(t)["summary"]["matched"], 3)

    def test_project_to_segment_interior_and_both_endpoints(self):
        t = cases()["R26"]["invalid"][0]
        a, b = distances(t)["data"]["clearances"]
        self.assertEqual((a["closest_x_m"], a["closest_y_m"], a["endpoint"], a["shortfall_m"]),
                         (5, 0, None, 0.15))
        self.assertEqual((b["closest_x_m"], b["closest_y_m"], b["endpoint"], b["distance_m"]),
                         (10, 0, "C", 1.2))
        t["trees"][0].update(x=-5, y=6)
        first = distances(t)["rows"][0]
        self.assertEqual((first["segment_id"], first["endpoint"], first["distance_m"]), ("A-B", "A", 5))
        t["trees"][0].update(x=-1, y=1)
        self.assertEqual(distances(t)["rows"][0]["distance_m"], 0)

    def test_reverse_order_and_different_coordinate_system_are_held(self):
        for key, change in (("routes", {"status": "planned"}), ("routes", {"status": "unverified"}),
                            ("routes", {"confirmed": False}), ("routes", {"point_count": 2}),
                            ("vertices", {"xy_system": "OTHER"}), ("vertices", {"axis_order": "YX"}),
                            ("vertices", {"unit": "mm"}), ("vertices", {"confirmed": 1}),
                            ("vertices", {"route_revision": "U01"}), ("vertices", {"sequence": 3}),
                            ("vertices", {"x": 0, "y": 0}), ("rules", {"metric": "slope"}),
                            ("rules", {"origin": "boundary"}), ("rules", {"minimum": -1})):
            t = landscape()
            t[key][0].update(change)
            self.assertEqual(distances(t)["summary"]["unresolved"], 2, change)
        t = landscape()
        t["vertices"].reverse()
        self.assertEqual(distances(t)["summary"]["matched"], 2)
        for i, r in enumerate(t["vertices"], 1):
            r["sequence"] = i
        self.assertEqual(distances(t)["summary"]["unresolved"], 2)
        t["routes"][0].update(first_node="C", last_node="A")
        self.assertEqual(distances(t)["summary"]["matched"], 2)

    def test_exact_boundary_and_declared_radii(self):
        t = landscape()
        t["trees"][0].update(y=1)
        self.assertEqual(distances(t)["summary"]["matched"], 2)
        t["trees"][0].update(y=0.999999)
        self.assertEqual(distances(t)["rows"][0]["shortfall_m"], 0.000001)
        t["rules"][0].update(origin="boundary", unit="mm", minimum=1000)
        t["trees"][0].update(y=1.15, radius=0.3)
        doc = distances(t)
        self.assertEqual((doc["rows"][0]["distance_m"], doc["rows"][0]["shortfall_m"]), (0.85, 0.15))
        self.assertIsNone(doc["rows"][1]["distance_m"])
        t["trees"][0].update(y=0.15)
        self.assertEqual(distances(t)["rows"][0]["distance_m"], 0)

    def test_wrong_tree_unit_and_wrong_vertex_are_never_silently_dropped(self):
        t = landscape()
        t["trees"][0].update(unit="ft")
        a, b = distances(t)["rows"]
        self.assertEqual((a["outcome"], b["outcome"]), ("unknown", "pass"))
        unchanged = deepcopy(t)
        unchanged["vertices"].pop(1)
        self.assertEqual(distances(unchanged)["summary"]["unresolved"], 2)
        t["vertices"].append(deepcopy(t["vertices"][0]))
        with self.assertRaisesRegex(ValueError, "GROUND_DUPLICATE_ID"):
            distances(t)
