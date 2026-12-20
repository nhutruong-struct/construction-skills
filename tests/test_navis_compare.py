"""In-memory synthetic Clash Detective checklist, independent of the BCF adapter."""
from copy import deepcopy
import json
import unittest
from uuid import UUID

from servers.navis_compare import compare


def guid(i):
    return str(UUID(int=i))


A, B, C, TEST, MODEL, HIT = [guid(i) for i in range(10, 16)]
LAST = "2026-01-02T10:20:30.0000001+07:00"


class CompareNavis(unittest.TestCase):
    def setUp(self):
        self.header = dict(test_id=TEST, status="Complete", type="Hard", last_run=LAST,
                           top_level_items=1, origin="saved", truncated=False, returned=1)
        self.hit = dict(result_id=HIT.upper(), item_a=A, item_b=B, status="New",
                        distance_raw=-0.012, test_status="Complete", origin="saved",
                        document_units="Millimeters", truncated=False)
        self.decoded = dict(models=[dict(model_id=MODEL)], tests=[dict(self.header)],
                            results=[self.header, self.hit])
        self.check = dict(result_id=HIT, item_a=B.upper(), item_b=A.upper(),
                          status="New", signed_distance_mm=-12)
        self.ref = dict(test_id=TEST.upper(), last_run=LAST, model_ids=[MODEL.upper()],
                        results=[self.check])

    def run_case(self, unit="m", sign="negative_penetration"):
        return compare(self.decoded, self.ref, unit, sign)

    def mismatch(self, *codes):
        case = self.run_case()
        self.assertFalse(case["matched"])
        self.assertFalse(case["reviewable"])
        self.assertTrue(set(codes) <= {x["code"] for x in case["issues"]}, case)

    def test_reversed_pair_case_preserved_and_reference_order_independent(self):
        self.header["returned"] = 2
        self.decoded["results"].append(dict(self.hit, result_id=C, status="Reviewed"))
        self.ref["results"].insert(0, dict(self.check, result_id=C, status="Reviewed"))
        before = deepcopy((self.decoded, self.ref))
        case = self.run_case()
        self.assertTrue(case["matched"] and case["reviewable"])
        self.assertEqual(case["issues"], [])
        self.assertEqual([row["result_id"] for row in case["rows"]], [HIT.upper(), C])
        self.assertEqual(case["rows"][0], dict(self.check, result_id=HIT.upper(), item_a=A, item_b=B))
        self.assertEqual(json.loads(json.dumps(case, allow_nan=False)), case)
        self.assertEqual((self.decoded, self.ref), before)

    def test_units_and_explicit_sign(self):
        for unit, raw, mm in [("ft", 0.125, -38.1), ("in", -0.1, 2.54), ("cm", 0.3, -3),
                              ("m", -0.012, 12), ("mm", 0, 0)]:
            with self.subTest(unit=unit):
                self.hit["distance_raw"] = raw
                self.check["signed_distance_mm"] = mm
                case = self.run_case(unit, "positive_penetration")
                self.assertTrue(case["reviewable"])
                self.assertEqual(case["rows"][0]["signed_distance_mm"], mm)

    def test_inclusive_absolute_mm_tolerance(self):
        for mm in (-12.001, -11.999):
            self.check["signed_distance_mm"] = mm
            self.assertTrue(self.run_case()["matched"])
        for mm in (-12.00100001, -11.99899999, 12):
            self.check["signed_distance_mm"] = mm
            self.mismatch("DISTANCE_MISMATCH")

    def test_missing_extra_and_repeated_model(self):
        self.ref["model_ids"] = [C, C.upper()]
        self.mismatch("MISSING_MODEL", "EXTRA_MODEL", "DUPLICATE_MODEL")

    def test_last_run_preserves_seventh_digit_and_offset(self):
        for value in (LAST.replace("1+", "2+"), LAST.replace("+07", "+08")):
            self.ref["last_run"] = value
            self.mismatch("LAST_RUN_MISMATCH")
        self.ref["last_run"] = LAST
        self.decoded["tests"][0]["last_run"] = LAST.replace("1+", "2+")
        self.mismatch("LAST_RUN_MISMATCH")

    def test_check_selected_test_by_guid_and_status(self):
        self.ref["test_id"] = C
        self.decoded["tests"].clear()
        self.mismatch("MISSING_TEST", "TEST_MISMATCH")

    def test_result_set_and_count(self):
        self.check.update(result_id=C)
        self.mismatch("MISSING_RESULT", "EXTRA_RESULT")
        self.ref["results"].clear()
        self.mismatch("RESULT_COUNT_MISMATCH", "EXTRA_RESULT")

    def test_duplicate_ids_on_either_side(self):
        self.ref["results"].append(dict(self.check, result_id=HIT.upper()))
        self.mismatch("DUPLICATE_RESULT")
        self.ref["results"].pop()
        self.decoded["results"].append(dict(self.hit, result_id=HIT))
        self.mismatch("DUPLICATE_RESULT")

    def test_multiple_discrepancies_on_one_row(self):
        self.check.update(item_a=C, status="Active", signed_distance_mm=12)
        self.mismatch("PAIR_MISMATCH", "STATUS_MISMATCH", "DISTANCE_MISMATCH")
        for issue in self.run_case()["issues"]:
            self.assertEqual(issue["result_id"], HIT.upper())

    def test_matching_but_held_for_review(self):
        for status, code in [("Approved", "APPROVED"), ("Resolved", "RESOLVED")]:
            self.check["status"] = self.hit["status"] = status
            case = self.run_case()
            self.assertTrue(case["matched"])
            self.assertFalse(case["reviewable"])
            self.assertEqual(case["issues"][0]["code"], code)

    def test_unrecognized_saved_status_and_reference_only_resolution(self):
        self.check["status"] = "Resolved"
        self.hit["status"] = "Other"
        self.mismatch("STATUS_MISMATCH", "OTHER_STATUS")
        self.assertIn("Resolved", self.run_case()["issues"][0]["message"])

    def test_incomplete_or_unsupported_test(self):
        for row in (self.header, self.decoded["tests"][0]):
            row.update(status="Old", type="Duplicate")
        self.hit["test_status"] = "Old"
        case = self.run_case()
        self.assertTrue(case["matched"])
        self.assertFalse(case["reviewable"])
        self.assertEqual({x["code"] for x in case["issues"]}, {"INCOMPLETE_TEST", "UNSUPPORTED_TEST"})

    def test_zero_and_review_limits_without_trimming(self):
        for size in (0, 100, 101, 199):
            self.header.update(returned=size, top_level_items=int(bool(size)))
            self.decoded["results"][1:] = [dict(self.hit, result_id=guid(i+20)) for i in range(size)]
            self.ref["results"] = [dict(self.check, result_id=guid(i+20)) for i in range(size)]
            case = self.run_case()
            self.assertTrue(case["matched"])
            self.assertEqual(case["reviewable"], size <= 100)
            self.assertEqual(len(case["rows"]), size)

    def test_invalid_reference_structure_and_values(self):
        for change in [dict(extra=True), dict(model_ids=[]), dict(model_ids=[guid(0)]),
                       dict(model_ids="bad"), dict(test_id="bad"), dict(last_run="2026-02-30T10:00:00"),
                       dict(results=None), dict(results=[self.check] * 200)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                compare(self.decoded, dict(self.ref, **change), "m", "negative_penetration")
        for change in [dict(extra=True), dict(result_id=guid(0)), dict(item_a=A), dict(status=""),
                       dict(status=True), dict(status="active"), *(dict(signed_distance_mm=x) for x in
                       [True, "0", None, float("nan"), float("inf"), 1_000_001])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.ref["results"] = [dict(self.check, **change)]
                self.run_case()

    def test_no_unit_or_sign_inference(self):
        for unit, sign in [("Millimeters", "negative_penetration"), ("mm", "absolute"), ([], "x")]:
            with self.assertRaisesRegex(ValueError, "UNVERIFIED_DISTANCE_CONVENTION"):
                self.run_case(unit, sign)
