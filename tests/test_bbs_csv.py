"""Round-trip synthetic BBS drafts using only the standard CSV reader."""
from codecs import BOM_UTF8
from copy import deepcopy
import csv
from io import StringIO
import unittest

from examples.lots.bbs_csv import build


def sample():
    row = dict(mark="0012", element_id="9223372036854775807", host_id="9007199254740993",
               host_mark="C01", level="L1", role="main", grade="CB400-V", shape="00",
               diameter_mm="15.9", quantity=3, unit_mm="1000.01", bends=0, hooks=0,
               profile="L1000.01", length_mm="3000.03", mass_kg="4.676", cut_mm=1001)
    other = dict(row, mark="0010", element_id="101", role="stirrup", shape="M_T1",
                 bends=4, hooks=2, profile='L, A+90R32, "cung", A-90R32')
    return dict(document='Mô hình, "thử"', revision="002", baseline_revision=None,
                status="review_required", write_allowed=False, rows=[row, other],
                changes=[dict(mark="OLD", change="removed")], patterns=[], laps=[])


def read(data):
    return csv.DictReader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)


class BbsCsv(unittest.TestCase):
    def test_utf8_bom_crlf_and_escaped_quotes(self):
        data = build(sample())
        self.assertIsInstance(data, bytes)
        self.assertTrue(data.startswith(BOM_UTF8))
        self.assertEqual(data.count(BOM_UTF8), 1)
        self.assertEqual(data.count(b"\r\n"), 3)
        self.assertTrue(data.endswith(b"\r\n"))
        self.assertNotRegex(data.replace(b"\r\n", b""), b"[\r\n]")
        self.assertIn('"Mô hình, ""thử"""'.encode(), data)

    def test_one_row_per_mark_in_source_order_with_draft_metadata(self):
        draft = sample()
        draft["baseline_revision"] = "001"
        reader = read(build(draft))
        self.assertEqual(reader.fieldnames, [
            "document", "revision", "status", "write_allowed", "mark", "element_id", "host_id",
            "host_mark", "level", "role", "grade", "shape", "diameter_mm", "quantity", "unit_mm",
            "bends", "hooks", "profile", "length_mm", "mass_kg", "cut_mm"])
        expected = [dict(document=draft["document"], revision="002", status="review_required",
                         write_allowed="false", **{k: str(v) for k, v in row.items()})
                    for row in draft["rows"]]
        self.assertEqual(list(reader), expected)

    def test_exact_text_and_precision_without_excel_formulas(self):
        draft = sample()
        draft["rows"][0].update(unit_mm="1000.0000000000000001", length_mm="3000.0000000000000003")
        data = build(draft)
        row = next(read(data))
        for key in ("mark", "host_id", "element_id", "shape", "unit_mm", "length_mm"):
            self.assertEqual(row[key], draft["rows"][0][key])
            self.assertIn(f'"{row[key]}"'.encode(), data)
        self.assertNotIn(b"=", data)

    def test_deterministic_without_mutating_or_leaking_extra_data(self):
        draft = sample()
        before = deepcopy(draft)
        data = build(draft)
        self.assertEqual(draft, before)
        draft["rows"][0] = dict(reversed(list(draft["rows"][0].items())))
        draft["internal_note"] = "private"
        self.assertEqual(build(draft), data)

    def test_formula_like_or_hidden_prefix_is_rejected_without_changing_codes(self):
        for value in ('=SUM(1,2)', '+1', '-1', '@A1', '   =1', '\t=1', '\r+1', '\n-2',
                      '\ufeff@A1', '\u200b=1', '\x00+1', '＝1', '＋1', '－1', '＠A1'):
            draft = sample()
            draft["rows"][1]["mark"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "mark"):
                build(draft)
            self.assertEqual(draft["rows"][1]["mark"], value)

    def test_guard_source_and_every_exported_row_field(self):
        for field in ("document", "revision", *sample()["rows"][0]):
            draft = sample()
            target = draft if field in draft else draft["rows"][0]
            target[field] = '=HYPERLINK("https://example.invalid","x")'
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                build(draft)

    def test_requires_read_only_draft(self):
        for override in (dict(status="approved"), dict(write_allowed=True), dict(write_allowed=0),
                         dict(approved=True), dict(rows=[]), dict(rows=[None])):
            with self.subTest(override=override), self.assertRaises(ValueError):
                build(dict(sample(), **override))

    def test_reject_missing_fields_or_noncanonical_values(self):
        for field, value in (("element_id", 123), ("host_id", "0"), ("profile", None),
                             ("quantity", True), ("bends", -1), ("hooks", 1.0), ("cut_mm", "1"),
                             ("diameter_mm", 15.9), ("mass_kg", "1.20"), ("unit_mm", "1e3"),
                             ("length_mm", "1,25")):
            draft = sample()
            draft["rows"][0][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, field):
                build(draft)
        draft = sample()
        del draft["rows"][0]["profile"]
        with self.assertRaisesRegex(ValueError, "profile"):
            build(draft)

    def test_reject_duplicate_mark_or_element(self):
        for field in ("mark", "element_id"):
            draft = sample()
            draft["rows"][1][field] = draft["rows"][0][field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "BBS_MARK_OR_ID"):
                build(draft)
