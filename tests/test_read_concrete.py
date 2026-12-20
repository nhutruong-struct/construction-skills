"""Check the offline face reader against synthetic geometry only."""
from copy import deepcopy
from itertools import permutations
import unittest

from servers.read_concrete import extract


class ReadConcrete(unittest.TestCase):
    def setUp(self):
        # A 300 x 400 column, centred on the global origin, 3 m high.
        points = [(-150, -200, 0), (150, -200, 0), (150, 200, 0), (-150, 200, 0),
                  (-150, -200, 3000), (150, -200, 3000), (150, 200, 3000), (-150, 200, 3000)]
        indices = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
                   (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        self.faces = [[list(points[i]) for i in face] for face in indices]
        self.header = dict(element_id="42", kind="column", level="Tầng 1", mark="C-01",
                           volume_m3="0.36")
        self.record = dict(self.header, faces=self.faces)
        self.expected = dict(self.header, min_mm=[-150, -200, 0], max_mm=[150, 200, 3000])

    def rejected(self, **updates):
        with self.assertRaises(ValueError):
            extract(dict(self.record, **updates))

    def test_all_kinds_and_no_input_mutation(self):
        before = deepcopy(self.record)
        for kind in ("footing", "column", "beam", "slab"):
            self.assertEqual(extract(dict(self.record, kind=kind)), dict(self.expected, kind=kind))
        self.assertEqual(self.record, before)

    def test_preserve_volume_even_if_it_needs_reconciliation(self):
        self.record["volume_m3"] = "0.359999999"
        self.assertEqual(extract(self.record)["volume_m3"], "0.359999999")

    def test_face_order_start_and_winding_are_independent(self):
        self.faces.reverse()
        for i, face in enumerate(self.faces):
            if i % 2:
                face.reverse()
            face[:] = face[i % 4:] + face[:i % 4]
        self.assertEqual(extract(self.record), self.expected)

    def test_only_eight_perimeter_orders_per_face(self):
        for index, corners in enumerate(self.faces):
            for order in permutations(range(4)):
                with self.subTest(face=index, order=order):
                    self.faces[index] = [corners[i] for i in order]
                    if (order[1] - order[0]) % 2 and (order[2] - order[1]) % 2:
                        self.assertEqual(extract(self.record), self.expected)
                    else:
                        self.rejected()
            self.faces[index] = corners

    def test_round_at_both_tolerance_limits(self):
        self.faces[1][0][:] = [-150.001, -199.999, 3000.001]
        self.faces[0][1][:] = [149.999, -200.001, -0.001]
        result = extract(self.record)
        self.assertEqual(result, self.expected)
        self.assertTrue(all(type(n) is int for n in result["min_mm"] + result["max_mm"]))

    def test_tolerance_exceeded_or_invalid_coordinate(self):
        for value in (-150.001001, -149.998999, -150.5, float("inf"), float("nan"),
                      "-150", None, False, [], {}):
            with self.subTest(value=value):
                self.faces[0][0][0] = value
                self.rejected()

    def test_repeated_face_cannot_replace_missing_plane(self):
        self.faces[2] = self.faces[5][::-1]
        self.rejected()

    def test_extra_face_and_missing_face(self):
        self.rejected(faces=self.faces + [self.faces[0]])
        self.rejected(faces=self.faces[:-1])

    def test_notch_or_additional_loop(self):
        self.faces[0][1:1] = [[-50, -200, 0], [-50, -100, 0], [50, -100, 0], [50, -200, 0]]
        self.rejected()
        self.faces[0] = [self.faces[1], self.faces[2]]
        self.rejected()

    def test_duplicate_corner_even_with_axis_aligned_edges(self):
        self.faces[0][2] = self.faces[0][0]
        self.rejected()

    def test_shift_single_face_creating_extra_vertices(self):
        for point in self.faces[1]:
            point[2] += 1
        self.rejected()

    def test_flat_or_skewed_solid(self):
        for face in self.faces:
            for point in face:
                if point[2]:
                    point[0] += 20
        self.rejected()
        for face in self.faces:
            for point in face:
                if point[2]:
                    point[0] -= 20
                    point[2] = 0
        self.rejected()

    def test_positive_int64_element_id(self):
        self.assertEqual(extract(dict(self.record, element_id=str(2**63 - 1)))["element_id"],
                         str(2**63 - 1))
        for value in ("", "0", "042", "42\n", "-12", "+12", "１", str(2**63), True, 42):
            self.rejected(element_id=value)

    def test_positive_decimal_volume(self):
        for value in ("0", "0.0", "01", "0.360", "1e-3", "-2", "NaN", "", 0.36, False, None):
            self.rejected(volume_m3=value)

    def test_kind_and_codes(self):
        for value in ("wall", "Column", [], None):
            self.rejected(kind=value)
        for field in ("level", "mark"):
            for value in ("", "\t", " C-01", "L1\nL2", "L1 ", None, 1):
                self.rejected(**{field: value})

    def test_bad_record_or_nested_types(self):
        for value in (None, [], {}, self.header):
            with self.assertRaises(ValueError):
                extract(value)
        self.rejected(holes=[])
        self.rejected(faces=None)
        for point in (None, [-150, -200], [-150, -200, 0, 1], (-150, -200, 0)):
            self.faces[0][0] = point
            self.rejected()
