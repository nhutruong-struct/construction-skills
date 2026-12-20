from copy import deepcopy
import json
import unittest

from examples.lots.bbs_trial import cases
from servers.bbs_pair import review_pair


class TestPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pair = [dict(source=f"BBS-{rev}.rvt", scope="C01, toàn cột",
                         **{k: case["input"][k] for k in ("document", "revision", "bars")})
                    for rev, case in cases().items()]

    def setUp(self):
        self.a, self.b = deepcopy(self.pair)
        self.bars = self.b["bars"]

    def blocked(self, code, mark=None):
        result = review_pair(self.a, self.b)
        self.assertFalse(result["comparable"])
        json.dumps(result, allow_nan=False)
        self.assertTrue(any(x["code"] == code and x["message"] and (mark is None or mark == x["mark"])
                            for x in result["issues"]), result["issues"])
        return result

    def test_readback_keeps_both_sources(self):
        self.bars.reverse()
        original = deepcopy(self.b)
        result = review_pair(self.a, self.b)
        self.assertEqual(self.b, original)
        self.assertTrue(result["comparable"], result["issues"])
        self.assertEqual(len(result["rows"]), 7)
        for row in result["rows"]:
            for side, extract in (("before", self.a), ("after", self.b)):
                ref, = row[side]
                bar = extract["bars"][ref["row"] - 1]
                self.assertEqual(bar["mark"], row["mark"])
                for key in ("source", "document", "revision", "scope"):
                    self.assertEqual(ref[key], extract[key])
                for key in ("mark", "host_mark", "host_id", "level", "element_id"):
                    self.assertEqual(ref[key], bar[key])
        t01 = next(r for r in result["rows"] if r["mark"] == "T01")
        self.assertNotEqual(t01["before"][0]["element_id"], t01["after"][0]["element_id"])

    def test_element_host_and_type_ids_can_change(self):
        for bar in self.bars:
            for k in ("host_id", "element_id", "type_id", "shape_id"):
                bar[k] = str(int(bar[k]) + 1000000)
        self.assertTrue(review_pair(self.a, self.b)["comparable"])

    def test_level_requires_crosswalk_even_with_consistent_host(self):
        for bar in self.bars:
            bar["level"] = "999"
        result = self.blocked("BBS_LEVEL_MISMATCH", "D01")
        self.assertEqual(len(result["issues"]), 7)
        self.bars[0]["mark"] = "D99"
        result = self.blocked("BBS_MISSING_MARK", "D99")
        self.assertFalse(any("candidates" in x for x in result["issues"]))

    def test_metadata(self):
        for key in ("source", "scope", "revision", "document"):
            with self.subTest(key=key):
                original = self.b[key]
                self.b[key] = " "
                self.blocked(f"BBS_INVALID_{key.upper()}")
                same = key in ("revision", "source")
                self.b[key] = self.a[key] if same else "Other"
                self.blocked(f"BBS_{key.upper()}_" + ("DUPLICATE" if same else "MISMATCH"))
                self.b[key] = original

    def test_unavailable_source(self):
        for data in (None, {}, {"bars": []}, {"bars": [None]}, {"bars": [0] * 65}):
            self.assertFalse(review_pair(data, data)["comparable"])

    def test_missing_fields(self):
        for key in ("mark", "shape", "role", "segments", "host_mark", "element_id"):
            with self.subTest(key=key):
                value = self.bars[0].pop(key)
                self.blocked("BBS_MISSING_MARK" if key == "mark" else "BBS_INVALID_BAR")
                self.bars[0][key] = value
        self.bars[0]["segments"][0]["mid"][0] = float("nan")
        self.blocked("BBS_INVALID_BAR", "D01")

    def test_missing_row_is_not_zero(self):
        del self.bars[0]
        row = self.blocked("BBS_MISSING_MARK", "D01")["rows"][0]
        self.assertEqual(row["after"], [])
        self.assertEqual(row["before"][0]["row"], 1)

    def test_duplicate_retains_both_rows(self):
        self.bars[1]["mark"] = "D01"
        result = self.blocked("BBS_DUPLICATE_MARK", "D01")
        self.assertEqual([ref["row"] for ref in result["rows"][0]["after"]], [1, 2])
        self.bars[1]["mark"] = "d01"
        self.blocked("BBS_DUPLICATE_MARK", "d01")

    def test_rename_does_not_combine_rows(self):
        self.bars[2]["mark"] = "T99"
        result = self.blocked("BBS_POSSIBLE_RENAME", "T01")
        issue = next(i for i in result["issues"] if i["code"] == "BBS_POSSIBLE_RENAME")
        self.assertEqual(issue["candidates"], ["T99"])
        self.assertEqual(len(result["rows"]), 8)

    def test_swap_bars_of_equal_length(self):
        self.bars[4]["mark"], self.bars[5]["mark"] = "T04", "T03"
        self.blocked("BBS_POSSIBLE_REUSE", "T03")

    def test_no_rename_inference_from_unreliable_extract(self):
        self.bars[2]["mark"] = "T99"
        self.b["scope"] = "C01, nửa cột"
        result = self.blocked("BBS_SCOPE_MISMATCH")
        self.assertFalse(any("candidates" in x for x in result["issues"]))
        self.b["scope"] = self.a["scope"]
        self.bars.append(self.bars[2])
        result = self.blocked("BBS_DUPLICATE_MARK")
        self.assertFalse(any("candidates" in x for x in result["issues"]))

    def test_reused_mark(self):
        self.bars[0]["role"] = "main"
        self.blocked("BBS_POSSIBLE_REUSE", "D01")

    def test_host(self):
        self.bars[0].update(host_id="888888", host_mark="C02")
        self.blocked("BBS_HOST_MISMATCH", "D01")
        self.bars[0]["host_mark"] = "C01"
        self.blocked("BBS_DUPLICATE_HOST_MARK")

    def test_duplicate_element_within_extract(self):
        self.bars[1]["element_id"] = self.bars[0]["element_id"]
        self.blocked("BBS_DUPLICATE_ID", "M01")
