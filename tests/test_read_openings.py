"""Replay the recorded faces and perturb independent copies of the evidence."""
from copy import deepcopy
from pathlib import Path
import unittest

from examples.lots.read_openings import extract
from servers.catalog import load


class ReadOpenings(unittest.TestCase):
    def setUp(self):
        self.proof = load(Path(__file__).resolve().parents[1] / "examples/lots/opening-observations.json")
        self.walls = self.proof["wall"]["captured"]
        self.inserts = self.proof["wall"]["inserts"]
        self.hole, self.outline = self.walls[0]["loops"]

    def rejected(self):
        with self.assertRaises(ValueError):
            extract(self.proof)

    def test_recorded_cuts_and_no_mutation(self):
        before = deepcopy(self.proof)
        fields = ("host_id", "insert_id", "kind", "width_mm", "height_mm", "x_mm", "y_mm")
        expected = [("301591", "301593", "door", 864, 2134, 1168, 0),
                    ("301591", "301594", "opening", 500, 500, 3600, 1200),
                    ("301592", "301595", "opening", 1200, 1000, 600, 900),
                    ("301592", "301596", "opening", 400, 400, 2900, 1400)]
        self.assertEqual(extract(self.proof), [dict(zip(fields, row)) for row in expected])
        self.assertEqual(self.proof, before)

    def test_independent_orders_loop_starts_and_winding(self):
        expected = extract(self.proof)
        self.inserts.reverse()
        self.walls.reverse()
        for wall in self.walls:
            wall["insertIds"].reverse()
            wall["loops"].reverse()
            for loop in wall["loops"]:
                loop.reverse()
                loop.append(loop.pop(0))
        self.inserts[0]["corners"].reverse()
        self.assertEqual(extract(self.proof), expected)

    def test_ids_sorted_numerically(self):
        self.inserts[-1]["insert_id"] = self.walls[1]["insertIds"][1] = 9
        self.assertEqual(extract(self.proof)[0]["insert_id"], "9")

    def test_changed_jambs_and_lintel_drive_door_dimensions(self):
        self.outline[1]["x"] = self.outline[2]["x"] = 2100
        self.outline[3]["x"] = self.outline[4]["x"] = 1100
        self.outline[2]["z"] = self.outline[3]["z"] = 2200
        door = extract(self.proof)[0]
        self.assertEqual((door["width_mm"], door["height_mm"], door["x_mm"]), (1000, 2200, 1100))

    def test_center_and_base_must_match_notch(self):
        self.inserts[0]["center"] += 1
        self.rejected()
        self.inserts[0]["center"] -= 1
        self.inserts[0]["base_mm"] = 1
        self.rejected()

    def test_no_skewed_jamb_or_slanted_lintel(self):
        self.outline[1]["x"] += 1
        self.rejected()
        self.outline[1]["x"] -= 1
        self.outline[3]["z"] -= 1
        self.rejected()

    def test_each_boundary_must_match_a_rectangular_loop(self):
        item = self.inserts[1]
        item["corners"][1]["x"] += 100
        self.rejected()
        self.hole[0]["x"] = self.hole[3]["x"] = 4200
        self.assertEqual(extract(self.proof)[1]["width_mm"], 600)
        item["rectangular"] = False
        self.rejected()

    def test_crossed_edges_same_set_of_vertices(self):
        self.hole[1], self.hole[2] = self.hole[2], self.hole[1]
        self.rejected()

    def test_missing_and_extra_loops(self):
        self.walls[0]["loops"].remove(self.hole)
        self.rejected()
        self.walls[0]["loops"].extend([self.hole, self.hole])
        self.rejected()

    def test_wrong_host_or_duplicate_id(self):
        self.inserts[1]["host_id"] = self.walls[1]["elementId"]
        self.rejected()
        self.inserts[1]["host_id"] = self.walls[0]["elementId"]
        self.inserts[1]["insert_id"] = self.walls[0]["insertIds"][1] = self.inserts[0]["insert_id"]
        self.rejected()

    def test_find_inserts_and_counts_must_agree(self):
        wall = self.walls[1]
        wall["openings"] = 1
        self.rejected()
        wall["openings"] = 2
        wall["insertIds"][0] = wall["insertIds"][1]
        self.rejected()

    def test_axis_and_units(self):
        axis = self.walls[1]["location"]
        axis["end"]["y"] += 1
        self.rejected()
        axis["end"]["y"] -= 1
        axis["unit"] = "ft"
        self.rejected()

    def test_no_curves_or_rounding(self):
        self.hole[0]["line"] = False
        self.rejected()
        self.hole[0]["line"] = True
        self.hole[0]["x"] = self.hole[3]["x"] = self.inserts[1]["corners"][1]["x"] = 4100.5
        self.rejected()

    def test_coincident_inserts_cannot_share_a_cut(self):
        self.inserts[3]["corners"] = deepcopy(self.inserts[2]["corners"])
        self.rejected()
        loops = self.walls[1]["loops"]
        loops[2] = deepcopy(loops[1])
        self.rejected()

    def test_missing_geometry_is_value_error(self):
        del self.walls[0]["loops"]
        self.rejected()
