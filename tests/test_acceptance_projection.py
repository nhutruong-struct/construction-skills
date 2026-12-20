"""Independent world-space and visibility checks for the BCF demo drawings."""
from copy import deepcopy
from importlib.util import find_spec
from itertools import product
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest

from examples.acceptance.bcf_trial import public_bcf
from examples.acceptance.projection import BOXES, public_views


ROOT = Path(__file__).resolve().parents[1]
GUIDS = ["3zh20KCK1PjhJoTQp8WFQs", "34CYTanr9Piv9Vxl_CGgKw"]


def _ray(x, y):
    focal = 120 / math.tan(math.radians(25))
    h, v = (x - 180) / focal, (120 - y) / focal
    return (-0.48 + 0.8 * h - 0.36 * v, 0.64 + 0.6 * h + 0.48 * v, -0.6 + 0.8 * v)


def _first_hit(x, y):
    """Cast an independent ray through a sample point into the two full boxes."""
    ray = _ray(x, y)
    eye = (4, -3.9, 5.25)
    hits = []
    for index, guid in enumerate(GUIDS):
        spans = [sorted(((lo - start) / d, (hi - start) / d))
                 for (lo, hi), start, d in zip(BOXES[guid], eye, ray, strict=True)]
        entry, axis = max((limits[0], i) for i, limits in enumerate(spans))
        if entry <= min(limits[1] for limits in spans):
            hits.append((entry, "W" + str(index), ("side", "front", "top")[axis]))
    if len(hits) == 2 and hits[0][0] == hits[1][0]:
        return [("overlap", "top")]
    return [min(hits)[1:]] if hits else []


def _inside(x, y, points):
    # Visible convex faces have negative signed area after the SVG y flip.
    return all((b - a) * (y - c) - (d - c) * (x - a) < 0
               for (a, c), (b, d) in zip(points, points[1:] + points[:1]))


class ProjectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = public_bcf()["receipt"]
        cls.plan, cls.perspective = public_views(cls.receipt)

    @unittest.skipUnless(find_spec("ifcopenshell"), "requires IfcOpenShell for independent vertex check")
    def test_pinned_boxes_are_exactly_the_selected_world_vertices(self):
        import ifcopenshell.geom

        model = ifcopenshell.open(str(ROOT / "examples/openbim/geometry.ifc"))
        settings = ifcopenshell.geom.settings()
        settings.set(settings.USE_WORLD_COORDS, True)
        self.assertEqual(set(BOXES), set(GUIDS))
        for index, guid in enumerate(GUIDS):
            wall = model.by_guid(guid)
            self.assertEqual((wall.is_a(), wall.Name), ("IfcWall", f"W{index}"))
            shape = ifcopenshell.geom.create_shape(settings, wall)
            coords = iter(shape.geometry.verts)
            vertices = {tuple(round(n, 9) for n in xyz) for xyz in zip(coords, coords, coords, strict=True)}
            self.assertEqual(vertices, set(product(*BOXES[guid])))
            self.assertEqual(len(vertices), 8)

    def test_both_view_axes_pass_through_volume_centre(self):
        common = [(max(a, c), min(b, d)) for (a, b), (c, d) in zip(*BOXES.values(), strict=True)]
        self.assertEqual(common, [(0.9, 1.1), (0, 0.2), (0, 3)])
        self.assertAlmostEqual(math.prod(hi - lo for lo, hi in common), 0.12)
        centre = [(a + b) / 2 for a, b in common]
        for camera in self.receipt["viewpoints"]:
            self.assertEqual(camera["aspect_ratio"], 360 / 240)
            self.assertEqual(camera["ifc_guids"], GUIDS)
            distance = math.dist(centre, camera["position_m"])
            for start, step, target in zip(camera["position_m"], camera["direction"], centre, strict=True):
                self.assertAlmostEqual(start + distance * step, target)

    def test_plan_vertical_span_and_orientation(self):
        self.assertEqual(self.plan["camera"], "OrthogonalCamera")
        self.assertEqual(self.receipt["viewpoints"][0]["scale_m"], 3)
        rectangles = []
        for face in self.plan["polygons"]:
            self.assertEqual(face["shade"], "top")
            xs, ys = zip(*face["points"])
            self.assertEqual({tuple(pt) for pt in face["points"]}, set(product(xs, ys)))
            rectangles.append((face["wall"], min(xs), max(xs), min(ys), max(ys)))
        # 80 SVG units/metre. +Y is up, so W1 extends further below centre.
        self.assertCountEqual(rectangles, [
            ("W0", 100, 172, 112, 128), ("W0", 188, 260, 112, 128),
            ("W1", 172, 188, 48, 112), ("W1", 172, 188, 128, 208),
            ("overlap", 172, 188, 112, 128),
        ])

    def test_perspective_nearest_surface_and_no_hidden_polygons(self):
        self.assertEqual(self.perspective["camera"], "PerspectiveCamera")
        self.assertEqual(self.receipt["viewpoints"][1]["field_of_view_deg"], 50)
        polygons = self.perspective["polygons"]
        self.assertCountEqual([len(p["points"]) for p in polygons], [3] * 2 + [4] * 9)
        sampled = set()
        for x in range(0, 360, 3):
            for y in range(0, 240, 3):
                px, py = x + 0.5, y + 0.5
                visible = [i for i, p in enumerate(polygons) if _inside(px, py, p["points"])]
                sampled.update(visible)
                observed = [(polygons[i]["wall"], polygons[i]["shade"]) for i in visible]
                self.assertEqual(observed, _first_hit(px, py), (px, py))
        self.assertEqual(sampled, set(range(len(polygons))))

    def test_far_faces_first_by_mean_vertex_depth(self):
        # Reconstruct depths by intersecting each ray with the face plane.
        means = []
        for face in self.perspective["polygons"]:
            if face["shade"] == "top":
                axis, delta = 2, 3 - 5.25
            elif face["shade"] == "front":
                axis, delta = 1, (0 if face["wall"] == "W0" else -1) + 3.9
            else:
                axis, delta = 0, (2 if face["wall"] == "W0" else 1.1) - 4
            depths = [delta / _ray(x, y)[axis] for x, y in face["points"]]
            self.assertGreater(min(depths), 0)
            means.append(sum(depths) / len(depths))
        self.assertEqual(means, sorted(means, reverse=True))

    def test_in_frame_and_serializable_without_site_packages(self):
        script = ("from examples.acceptance.projection import public_views; "
                  "from examples.acceptance.bcf_trial import public_bcf; "
                  "import json; print(json.dumps(public_views(public_bcf()['receipt']), allow_nan=False))")
        raw = subprocess.check_output([sys.executable, "-B", "-S", "-c", script], cwd=ROOT)
        self.assertEqual(json.loads(raw), [self.plan, self.perspective])
        for view in (self.plan, self.perspective):
            for face in view["polygons"]:
                for x, y in face["points"]:
                    self.assertTrue(0 < x < 360 and 0 < y < 240)

    def test_refuse_other_sources_selections_or_cameras(self):
        for field, value in (("up", [0, -1, 0]), ("direction", [0, 0, 1]), ("scale_m", 6),
                             ("aspect_ratio", 1), ("ifc_guids", GUIDS[::-1]),
                             ("position_m", [1, 0, 3]), ("field_of_view_deg", 60),
                             ("source_sha256", "0" * 64)):
            changed = deepcopy(self.receipt)
            if field == "source_sha256":
                changed[field] = value
            else:
                changed["viewpoints"][int(field == "field_of_view_deg")][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "PROJECTION_MISMATCH"):
                public_views(changed)


if __name__ == "__main__":
    unittest.main()
