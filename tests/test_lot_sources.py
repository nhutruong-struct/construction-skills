"""Checks on declared lot metadata only, using synthetic examples."""
from copy import deepcopy
from itertools import permutations
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, FormatChecker

from servers.lot_sources import records_schema, verify


def sample():
    scope, day = "T4-T01", "2024-02-29"
    qa = dict(source="ITP-A", revision="B", scope=scope)
    sources = dict(qs=dict(source="MODEL-01", revision="R01"),
                   qa=dict(**qa, request=dict(id="YC-42", **qa)),
                   planning=dict(source="PLAN-01", revision="R03", data_date=day),
                   prices=dict(source="GIA-2024", revision="C.1"))
    rows = [dict(discipline=name, source=data["source"], revision=data["revision"],
                 scope=scope, data_date=day) for name, data in sources.items()]
    return dict(source="Lô số 4 (đợt 2)", revision="R05", scope=scope, data_date=day,
                records=rows, **sources)


class LotSources(unittest.TestCase):
    validator = Draft202012Validator(records_schema(), format_checker=FormatChecker())

    def test_each_document_keeps_its_revision_in_any_order(self):
        data = sample()
        for rows in permutations(data["records"]):
            data["records"] = list(rows)
            before = deepcopy(data)
            self.validator.validate(data["records"])
            self.assertIsNone(verify(data))
            self.assertEqual(data, before)

    def test_full_worker_inputs_keep_their_own_metadata(self):
        data = sample()
        folders = ("qs-wall-boq", "qa-inspection-dossier", "planning-lookahead")
        for row, folder in zip(data["records"][:3], folders, strict=True):
            path = Path(__file__).resolve().parents[1] / "skills" / folder / "examples/case.json"
            data[row["discipline"]] = record = json.loads(path.read_bytes())["input"]
            row.update(source=record["source"], revision=record["revision"])
        data.update(data_date=data["planning"]["data_date"], scope=data["qa"]["scope"])
        for row in data["records"]:
            row.update(data_date=data["data_date"], scope=data["scope"])
        self.assertIsNone(verify(data))

    def test_missing_or_malformed_sources(self):
        for key in ("source", "revision", "scope", "data_date", "records", "qs", "qa",
                    "planning", "prices"):
            for omit in (True, False):
                with self.subTest(key=key, omit=omit):
                    data = sample()
                    if omit:
                        del data[key]
                    else:
                        data[key] = []
                    with self.assertRaises(ValueError):
                        verify(data)
        for obj in (None, False, [], "LOT"):
            with self.assertRaisesRegex(ValueError, "LOT_INVALID_INPUT"):
                verify(obj)

    def test_records_must_be_four_closed_objects(self):
        rows = sample()["records"]
        for replacement in (rows[:-1], rows + rows[:1], [*rows[:3], None],
                            [*rows[:3], dict(rows[3], path="GIA")],
                            [*rows[:3], dict(rows[3], discipline=[])],
                            [*rows[:3], dict(rows[3], discipline="Prices")]):
            with self.subTest(replacement=replacement):
                self.assertFalse(self.validator.is_valid(replacement))
                with self.assertRaises(ValueError):
                    verify(dict(sample(), records=replacement))
        for key in rows[0]:
            data = sample()
            del data["records"][0][key]
            self.assertFalse(self.validator.is_valid(data["records"]))
            with self.assertRaisesRegex(ValueError, "LOT_INVALID_RECORD"):
                verify(data)

    def test_duplicate_discipline_even_with_different_metadata(self):
        for exact in (True, False):
            data = sample()
            if exact:
                data["records"][3] = data["records"][0].copy()
            else:
                data["records"][3]["discipline"] = "qs"
            with self.assertRaisesRegex(ValueError, "LOT_DUPLICATE_DISCIPLINE"):
                verify(data)

    def test_unsafe_document_identifiers_fail_even_if_matched(self):
        for key in ("source", "revision"):
            for value in (".", "A..B", "../item", "A/B", "C:\\file", "a:b", "A\n", "A ",
                          " A", "A\u200bB", "x" * 129, "", 42, None):
                with self.subTest(key=key, value=value):
                    data = sample()
                    data["records"][0][key] = data["qs"][key] = value
                    for invalid in (dict(sample(), **{key: value}), data):
                        with self.assertRaisesRegex(ValueError, "EXPECTED_DOCUMENT_CODE_OR_REVISION"):
                            verify(invalid)

    def test_each_reference_is_exact_and_case_sensitive(self):
        for index, row in enumerate(sample()["records"]):
            for key in ("source", "revision", "scope", "data_date"):
                with self.subTest(discipline=row["discipline"], key=key):
                    data = sample()
                    changed = "2024-02-28" if key == "data_date" else row[key].lower()
                    data["records"][index][key] = changed
                    with self.assertRaisesRegex(ValueError, f"LOT_{key.upper()}_MISMATCH"):
                        verify(data)

    def test_malformed_lot_even_when_all_sources_agree(self):
        for scope in ("", ".", " A", "A..B", "../B", "x" * 49, False):
            data = sample()
            for obj in (data, data["qa"], data["qa"]["request"], *data["records"]):
                obj["scope"] = scope
            with self.assertRaisesRegex(ValueError, "LOT_INVALID_SCOPE"):
                verify(data)

    def test_cut_off_requires_real_iso_calendar_date(self):
        for day in ("2025-02-29", "0000-01-01", "2024-04-31", "20240301", "2024-W08-4",
                    "2024-3-1", "2024-02-29Z", "2024-02-29T00:00:00", "２０２４-０２-２９", 1):
            with self.subTest(day=day):
                data = sample()
                for obj in (data, data["planning"], *data["records"]):
                    obj["data_date"] = day
                with self.assertRaisesRegex(ValueError, "LOT_INVALID_DATA_DATE"):
                    verify(data)

    def test_planning_cut_off_and_qa_scope_are_independent_checks(self):
        for name, key, changed in (("planning", "data_date", "2024-03-01"), ("qa", "scope", "T4-t01")):
            data = sample()
            data[name][key] = changed
            with self.assertRaisesRegex(ValueError, f"LOT_{key.upper()}_MISMATCH"):
                verify(data)

    def test_qa_request_is_mandatory_for_cross_discipline_join(self):
        for request in (None, [], {}, dict(sample()["qa"]["request"], id="../test")):
            data = sample()
            data["qa"]["request"] = request
            with self.assertRaisesRegex(ValueError, "LOT_QA_REQUEST_REQUIRED"):
                verify(data)

    def test_qa_request_must_refer_to_same_scope_itp_and_revision(self):
        for key in ("source", "scope", "revision"):
            data = sample()
            data["qa"]["request"][key] = data["qa"][key].lower()
            with self.assertRaisesRegex(ValueError, f"LOT_{key.upper()}_MISMATCH"):
                verify(data)
