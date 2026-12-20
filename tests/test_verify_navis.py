"""Synthetic Plugin.cs saved results and Hub report pages. No Autodesk session."""
from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import json
import unittest
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from examples.trades.export_bcf import build, verify
from servers import clash_bcf_review
from servers.verify_navis import review, run


TEST, A, B, C, D = [str(UUID(int=i)) for i in range(10, 15)]
R1, R2, R3, R4 = [str(UUID(int=i)) for i in range(26, 30)]
LAST = "2026-01-02T10:20:30.0000000+07:00"
REPORT = dict(report_id="rep_" + "a" * 24, count=4)


def _hit(key, a, b, raw, status="New"):
    return dict(result_id=key, name="Mẫu", status=status, test_status="Complete",
                item_a=a, item_b=b, distance_raw=raw, document_units="Millimeters",
                origin="saved", truncated=False)


def _case(*hits):
    # One group can contain several individual results.
    header = dict(test_id=TEST, name="Mẫu", type="Clearance", status="Complete", last_run=LAST,
                  top_level_items=int(bool(hits)), tolerance_raw=0.05, document_units="Millimeters",
                  origin="saved", returned=len(hits), truncated=False)
    return dict(rows=[header, *hits], test_id=TEST, last_run=LAST, source="DEMO", revision="R02",
                scope="L2-KC", distance_unit="m", sign_convention="negative_penetration",
                labels={r["result_id"]: dict(storey="T02", system="KC+DHKK") for r in hits},
                hard_tolerance_mm=3, clearance_mm=50, previous_issues=[
                    dict(issue_id="I-1", scope="L2-KC", a=B, b=A, rechecked=True),
                    dict(issue_id="I-2", scope="L2-KC", a=C, b=D, rechecked=True)])


def _example():
    return _case(_hit(R1, A.upper(), B, -0.008), _hit(R2, B, A, -0.012, "Active"),
                 _hit(R3, A, C, 0.025, "Reviewed"), _hit(R4, C, D, 0.05))


def _pages(rows):
    # Model an ordered subject split across two pages, even for short fixture names.
    parts = []
    for i, row in enumerate(rows, 1):
        raw = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if i == 2:
            raw = raw[:-1].ljust(480) + "}"
        for start in range(0, len(raw), 480):
            parts.append(dict(subject=f"navisworks-{i}", rule="results", outcome="info",
                              detail=raw[start:start + 480]))
    return [dict(rows=parts[:2], next_cursor="more"), dict(rows=parts[2:], next_cursor=None)]


class VerifyNavis(unittest.TestCase):
    def setUp(self):
        self.args = _example()
        self.header, self.first = self.args["rows"][:2]
        self.context = {k: v for k, v in self.args.items() if k != "rows"}

    def test_single_hard_clash(self):
        args = _case(_hit(R1, A, B, -0.012))
        args["rows"][0].update(type="Hard", tolerance_raw=0.003)
        args.update(previous_issues=[], clearance_mm=0)
        case = run(args)
        self.assertEqual(case["input"]["clashes"][0]["signed_distance_mm"], -12)
        self.assertEqual(case["output"]["summary"]["hard"], 1)
        self.assertEqual(case["output"]["summary"]["close_candidate"], 0)
        self.assertEqual(case["output"]["draft_topics"][0]["action"], "create")

    def test_reassemble_and_review(self):
        pages = _pages(self.args["rows"])
        before = deepcopy(pages)
        case = review(REPORT, pages, self.context)
        self.assertEqual(case, run(self.args))
        self.assertEqual(before, pages)
        self.assertEqual(case["tool"], "clash_bcf_review")
        self.assertEqual(case["output"], clash_bcf_review.run(case["input"]))
        self.assertEqual(json.loads(json.dumps(case, allow_nan=False)), case)
        data = case["input"]
        self.assertEqual(data["origin"], "navisworks")
        self.assertEqual(data["clashes"][0]["a"], A.upper())
        self.assertEqual([r["signed_distance_mm"] for r in data["clashes"]], [-8, -12, 25, 50])
        self.assertEqual(case["output"]["summary"], dict(
            results=4, duplicates=1, within_tolerance=1, hard=1, clearance=1, create=1,
            update=1, close_candidate=0, not_checked=1))

    def test_pair_and_source_identity(self):
        before = deepcopy(self.args)
        case = run(self.args)
        self.assertEqual(self.args, before)
        self.args["previous_issues"].clear()
        self.assertEqual(len(case["input"]["previous_issues"]), 2)
        out = case["output"]
        self.assertEqual((out["source"], out["revision"], out["scope"]), ("DEMO", "R02", "L2-KC"))
        hard, gap = out["draft_topics"]
        self.assertEqual((hard["action"], hard["issue_id"], hard["result_ids"]), ("update", "I-1", [R2, R1]))
        self.assertEqual((gap["action"], gap["kind"], gap["result_ids"]), ("create", "clearance", [R3]))
        self.assertEqual((hard["navis_ids"], hard["ifc_guids"]), ([A, B], []))
        self.assertEqual(out["groups"], [dict(storey="T02", system="KC+DHKK", hard=1, clearance=1)])

    def test_guid_matching_keeps_saved_result_spelling(self):
        self.header["test_id"] = TEST.upper()
        self.args["rows"][2]["result_id"] = R2.upper()
        self.args["rows"][4]["result_id"] = R4.upper()
        labels = self.args["labels"]
        labels[R1.upper()] = labels.pop(R1)
        self.args["previous_issues"][0].update(a=A.upper(), b=B.upper())
        before = deepcopy(self.args)
        case = run(self.args)
        self.assertEqual(case, review(REPORT, _pages(self.args["rows"]), self.context))
        self.assertEqual(self.args, before)
        saved_ids = [r["result_id"] for r in case["input"]["clashes"]]
        self.assertEqual(saved_ids, [R1, R2.upper(), R3, R4.upper()])
        out = case["output"]
        hard = out["draft_topics"][0]
        self.assertEqual((hard["issue_id"], hard["navis_ids"]), ("I-1", [A, B]))
        self.assertEqual(hard["result_ids"], [R2.upper(), R1])
        self.assertEqual(out["within_tolerance"][0]["result_ids"], [R4.upper()])
        self.assertFalse(out["scope_complete"])
        self.assertEqual(out["summary"]["close_candidate"], 0)

    def test_label_collisions_and_missing_matches(self):
        for key, error in [(R1.upper(), "DUPLICATE_RESULT_LABEL"), (TEST, "INVALID_LABEL_MAP"),
                           (str(UUID(int=0)), "INVALID_GUID")]:
            labels = self.args["labels"].copy()
            labels[key] = labels.pop(R2)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, error):
                run(dict(self.args, labels=labels))

    def test_bcf_open_drafts_only(self):
        case = run(self.args)
        payload = build(case)
        self.assertEqual(payload, build(case))
        with ZipFile(BytesIO(payload)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(ET.fromstring(archive.read("bcf.version")).get("VersionId"), "2.1")
            entries = [n for n in archive.namelist() if n.endswith("/markup.bcf")]
            self.assertEqual(len(entries), 2)
            topics = {}
            for name in entries:
                markup = ET.fromstring(archive.read(name))
                topic = markup.find("Topic")
                self.assertEqual(topic.get("TopicStatus"), "Open")
                self.assertIsNone(markup.find("Viewpoints"))
                self.assertNotIn("IFC GlobalId", topic.findtext("Description"))
                topics[topic.findtext("Priority")] = topic
            self.assertIn(f"Navisworks InstanceGuid {A} / {B}", topics["high"].findtext("Description"))
            self.assertIn(f"Navisworks InstanceGuid {A} / {C}", topics["normal"].findtext("Description"))
            self.assertIn("issue_id=I-1", [label.text for label in topics["high"].findall("Labels")])
            self.assertNotIn(b"I-2", payload)
            self.assertNotIn(R4.encode(), payload)

    @unittest.skipUnless(find_spec("bcf"), "bcf-client from requirements-phase1.txt is optional")
    def test_bcf_client_readback(self):
        case = review(REPORT, _pages(self.args["rows"]), self.context)
        self.assertEqual(verify(build(case), case), 2)

    def test_distance_scale_is_explicit(self):
        for unit, raw, expected in [("m", -0.012, -12), ("cm", -1.2, -12), ("mm", -12, -12),
                                    ("ft", -0.125, -38.1), ("in", 0.1, 2.54)]:
            with self.subTest(unit=unit):
                args = _case(_hit(R1, A, B, raw))
                args["distance_unit"] = unit
                result = run(args)
                self.assertEqual(result["input"]["clashes"][0]["signed_distance_mm"], expected)
                self.assertEqual(result["output"]["hard_tolerance_mm"], 3)
                args["sign_convention"] = "positive_penetration"
                self.assertEqual(run(args)["input"]["clashes"][0]["signed_distance_mm"], -expected)

    def test_thresholds_and_contact(self):
        for raw, kind in [(-0.003, "within_tolerance"), (-0.003000001, "hard"), (0, "clearance"),
                          (0.049999, "clearance"), (0.05, "within_tolerance")]:
            with self.subTest(raw=raw):
                out = run(_case(_hit(R1, A, B, raw)))["output"]
                self.assertEqual(out["summary"][kind], 1)
                self.assertEqual(out["summary"]["close_candidate"], 0)
        args = _case(_hit(R1, A, B, -0.1))
        args.update(distance_unit="ft", hard_tolerance_mm=30.48)
        self.assertEqual(run(args)["output"]["summary"]["within_tolerance"], 1)

    def test_stored_results_never_establish_coverage(self):
        for args in [_case(), _case(_hit(R1, A, B, -0.002))]:
            out = run(args)["output"]
            self.assertIs(out["scope_complete"], False)
            self.assertEqual(out["draft_topics"], [])
            self.assertEqual(out["summary"]["close_candidate"], 0)
            self.assertEqual(out["follow_up"], [
                dict(issue_id=k, action="not_checked", reason="incomplete_scope") for k in ("I-1", "I-2")])
        with self.assertRaises(ValueError):
            run(dict(self.args, scope_complete=True))

    def test_report_count_excludes_header_and_fragments(self):
        pages = _pages(self.args["rows"])
        for change in [dict(count=3), dict(count=5), dict(count=6), dict(count=4.0),
                       dict(report_id=""), dict(report_id="../demo")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                review(dict(REPORT, **change), pages, self.context)
        with self.assertRaises(ValueError):
            review(REPORT, pages, self.args)

    def test_reject_missing_or_mixed_pages(self):
        pages = _pages(self.args["rows"])
        for bad in [[], pages[:1], pages[1:], pages[::-1], pages * 2,
                    [pages[0], dict(pages[1], rows=pages[1]["rows"][1:])]]:
            with self.assertRaises(ValueError):
                review(REPORT, bad, self.context)
        for changes in [dict(rule="tests"), dict(subject="navisworks-3"), dict(outcome="unknown"),
                        dict(detail="[]{}"), dict(detail='{"returned":1,"returned":2}'), dict(detail="")]:
            bad = deepcopy(pages)
            bad[0]["rows"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                review(REPORT, bad, self.context)

    def test_reject_incomplete_or_mixed_saved_extract(self):
        for index, changes in [
            (0, dict(returned=3)), (0, dict(returned=True)), (0, dict(top_level_items=0)),
            (0, dict(status="Partial")), (0, dict(type="Duplicates")), (0, dict(origin="rerun")),
            (0, dict(tolerance_raw=float("nan"))), (0, dict(document_units="")), (1, dict(name="../demo")),
            (0, dict(truncated=True)), (1, dict(truncated=True)), (1, dict(truncated=0)),
            (1, dict(test_status="Partial")), (1, dict(document_units="Meters")), (1, dict(origin="preview")),
        ]:
            args = deepcopy(self.args)
            args["rows"][index].update(changes)
            with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                run(args)
        with self.assertRaises(ValueError):
            run(dict(self.args, rows=self.args["rows"][:-1]))

    def test_pin_saved_test_and_run(self):
        for change in [dict(test_id=A), dict(last_run="2025-01-01T00:00:00")]:
            with self.assertRaisesRegex(ValueError, "WRONG_SAVED_TEST"):
                run(dict(self.args, **change))
        for date in ["", "2026-02-31T00:00:00", "old", None]:
            self.header["last_run"] = date
            with self.assertRaisesRegex(ValueError, "INVALID_LAST_RUN"):
                run(dict(self.args, last_run=date))

    def test_do_not_reopen_approved_or_resolved(self):
        for status in ("Approved", "Resolved", "", "Unknown"):
            self.first["status"] = status
            with self.assertRaisesRegex(ValueError, "VERIFY_RESULT_STATUS"):
                run(self.args)

    def test_ids_and_duplicates(self):
        for changes in [dict(result_id=""), dict(item_a=None),
                        dict(item_b=str(UUID(int=0))), dict(item_b=A), dict(item_a="1" * 22)]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run(dict(self.args, rows=[self.header, dict(self.first, **changes), *self.args["rows"][2:]]))
        for duplicate in (R1, R1.upper()):
            self.args["rows"][2]["result_id"] = duplicate
            with self.assertRaisesRegex(ValueError, "DUPLICATE_RESULT"):
                run(self.args)
        self.args["rows"][2]["result_id"] = R2
        self.args["previous_issues"][0]["a"] = "1" * 22
        with self.assertRaises(ValueError):
            run(self.args)

    def test_labels_must_match_all_results_and_each_pair(self):
        labels = self.args["labels"]
        for bad in [{}, dict(labels, extra=labels[R1]), dict(labels, **{R2: dict(storey="T03", system="KC")}),
                    {**labels, R3: dict(storey="T02", system="KC/MEP")}, {**labels, R4: dict(storey="T02")}]:
            with self.assertRaises(ValueError):
                run(dict(self.args, labels=bad))

    def test_invalid_measurements_and_unverified_conventions(self):
        for raw in [None, True, "3", float("nan"), float("inf"), -1000.01, 10**500]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                run(_case(_hit(R1, A, B, raw)))
        for changes in [dict(distance_unit=""), dict(distance_unit="document_units"), dict(distance_unit=[]),
                        dict(sign_convention="absolute"), dict(sign_convention=True), dict(hard_tolerance_mm=-1),
                        dict(clearance_mm=float("nan")), dict(source="../demo")]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                run(dict(self.args, **changes))

    def test_required_fields_and_batch_limit(self):
        for field in self.args:
            with self.subTest(field=field), self.assertRaises(ValueError):
                run({k: v for k, v in self.args.items() if k != field})
        hits = [_hit(str(UUID(int=100 + i)), A, B, -0.012) for i in range(101)]
        self.assertEqual(run(_case(*hits[:100]))["output"]["summary"]["results"], 100)
        with self.assertRaisesRegex(ValueError, "INVALID_BATCH"):
            run(_case(*hits))
