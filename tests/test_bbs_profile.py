"""Synthetic planar centrelines, independent of the Revit reader."""
from copy import deepcopy
import math
import unittest

from examples.lots.bbs_profile import project


def line(a, b):
    mid = [(x + y) / 2 for x, y in zip(a, b)]
    length = f"{math.dist(a, b):.6f}".rstrip("0").rstrip(".")
    return dict(kind="line", a=list(a), mid=mid, b=list(b), length_mm=length)


def arc(a, mid, b, length):
    return dict(kind="arc", a=list(a), mid=list(mid), b=list(b), length_mm=length)


def u_bar(point):
    return [line(point(0, 100), point(0, 0)),
            arc(point(0, 0), point(50, -50), point(100, 0), "157.079633"),
            line(point(100, 0), point(100, 100))]


class BbsProfile(unittest.TestCase):
    def test_vertical_line(self):
        result = project([line([15, 20, -5], [15, 20, 1010.9])])
        self.assertEqual(result["path"], "M 240 204 L 240 36")
        label, = result["labels"]
        self.assertEqual(label["text"], "1015.9")
        self.assertEqual(label["y"], 120)
        self.assertGreater(abs(label["x"] - 240), 30)

    def test_u_bar_on_three_planes(self):
        def inclined(x, y):
            # Orthogonal unit directions with nonzero offsets in all axes.
            return [80000 + .8*x - .36*y, -50000 + .6*x + .48*y, 10000 + .8*y]

        for point in (lambda x, y: [x, y, 0], lambda x, y: [x, 0, y], inclined):
            with self.subTest(plane=point):
                segments = u_bar(point)
                before = deepcopy(segments)
                result = project(segments)
                self.assertEqual(segments, before)
                self.assertEqual(result["path"],
                                 "M 184 36 L 184 148 A 56 56 0 0 0 296 148 L 296 36")
                self.assertEqual([s["text"] for s in result["labels"]], ["100", "100"])

    def test_closed_stirrup(self):
        def bend(a, mid, b):
            return arc([*a, 0], [*mid, 0], [*b, 0], "15.707963")

        segments = [
            line([10, 0, 0], [190, 0, 0]),
            bend((190, 0), (197.071068, 2.928932), (200, 10)),
            line([200, 10, 0], [200, 90, 0]),
            bend((200, 90), (197.071068, 97.071068), (190, 100)),
            line([190, 100, 0], [10, 100, 0]),
            bend((10, 100), (2.928932, 97.071068), (0, 90)),
            line([0, 90, 0], [0, 10, 0]),
            bend((0, 10), (2.928932, 2.928932), (10, 0)),
        ]
        result = project(segments)
        self.assertRegex(result["path"], r"^[MLA. 0-9]+$")
        path = result["path"].split()
        self.assertEqual(path.count("M"), 1)
        self.assertEqual(path.count("A"), 4)
        self.assertEqual(path.count("L"), 4)
        self.assertEqual(path[1:3], path[-2:])
        for i, command in enumerate(path):
            if command == "A":
                self.assertAlmostEqual(float(path[i+1]), 16.8, places=5)
                self.assertEqual(path[i+1], path[i+2])
                self.assertEqual(path[i+3:i+6], ["0", "0", "0"])
        self.assertEqual([s["text"] for s in result["labels"]], ["180", "80", "180", "80"])
        for label in result["labels"]:
            self.assertTrue(20 <= label["x"] <= 460 and 13 <= label["y"] <= 227)

    def test_opposite_sweeps_on_yz_plane(self):
        first = arc([1, 0, 0], [1, 7.071068, 2.928932], [1, 10, 10], "15.707963")
        second = arc([1, 10, 10], [1, 12.928932, 17.071068], [1, 20, 20], "15.707963")
        result = project([first, second])
        path = result["path"].split()
        self.assertEqual([path[i+5] for i, c in enumerate(path) if c == "A"], ["0", "1"])
        self.assertEqual(result["labels"], [])

    def test_extrema_between_sample_points(self):
        # The semicircle reaches x=8 and y=-1 away from the three given points.
        result = project([arc([0, 0, 0], [7, 1, 0], [6, 8, 0], "15.707963")])
        path = result["path"].split()
        self.assertAlmostEqual(float(path[4]), 5 * 168 / 9, places=5)
        self.assertAlmostEqual(float(path[1]), 240 - 4 * 168 / 9, places=5)
        self.assertAlmostEqual(float(path[-1]), 36)

    def test_short_ends_and_close_parallel_lines(self):
        points = [[0, 0, 0], [1000, 0, 0], [1000, 1, 0], [0, 1, 0],
                  [0, 2, 0], [1000, 2, 0]]
        labels = project([line(a, b) for a, b in zip(points, points[1:])])["labels"]
        self.assertEqual([label["text"] for label in labels], ["1000", "1000"])
        self.assertGreater(abs(labels[0]["y"] - labels[1]["y"]), 26)

    def test_segment_limits(self):
        segments = [line([x, 0, 0], [x+1, 0, 0]) for x in range(33)]
        self.assertEqual(project(segments[:32])["path"].count("L"), 32)
        for invalid in ([], segments):
            with self.assertRaises(ValueError):
                project(invalid)

    def test_reject_invalid_geometry_and_label(self):
        segment = line([0, 0, 0], [10, 0, 0])
        for invalid in (dict(segment, kind="arc"), dict(segment, b=[0, 0, 0]),
                        dict(segment, a=[math.nan, 0, 0]), dict(segment, length_mm="<svg>")):
            with self.assertRaises(ValueError):
                project([invalid])
