"""Review synthetic metadata and prove that an affected requirement stays local."""

from copy import deepcopy
import unittest

from examples.workbench import proof
from examples.workbench.extended import Scratch
from examples.workbench.standards import cases as legacy_cases
from examples.workbench.standards_matrix import CATALOGUE, MATRIX, TOOL, cases, revised_case
from servers import reviews, standards_matrix
from servers.review_export import draft_csv
from servers.storage import encode


def _line(doc, key):
    row, = (row for row in doc["rows"] if row["subject"] == key)
    return row


class StandardsMatrix(unittest.TestCase):
    def execute(self, case=None):
        case = case or cases()[TOOL]
        project = Scratch("read_only")
        try:
            for key, content in case["assets"].items():
                project.put("json", content, key)
            ctx = reviews.Sources(project)
            rules = ctx.json(case["args"]["project_rules_id"])
            doc = standards_matrix.review(case["args"], ctx, rules)
            doc["trace"] = ctx.trace(TOOL, case["args"])
            encode(doc)
            return doc
        finally:
            project.connection.close()

    def test_matrix_and_legacy_profiles_work_through_the_same_hub_command(self):
        for case in (cases()[TOOL], revised_case(), legacy_cases()[TOOL]):
            doc = proof.invoke(TOOL, case)
            self.assertEqual(doc["summary"], case["expect"])

    def test_three_requirements_keep_two_independent_of_the_conflict(self):
        case = cases()[TOOL]
        doc = self.execute(case)
        self.assertEqual(doc["summary"], case["expect"])
        self.assertEqual([r["subject"] for r in doc["rows"]], ["Y01", "Y02", "Y03"])
        self.assertEqual([r["outcome"] for r in doc["rows"]], ["info", "info", "unknown"])
        conflict = _line(doc, "Y03")
        self.assertEqual([b["candidate_id"] for b in conflict["bases"]], ["demo-basis-a", "demo-basis-b"])
        self.assertEqual([b["locator"] for b in conflict["bases"]], ["Bảng giả định 3", "Bảng giả định 4"])
        self.assertNotIn("selected_candidate_id", conflict["confirmation"])
        self.assertTrue(draft_csv(doc["rows"]).startswith(b"\xef\xbb\xbf"))

    def test_confirmed_revision_changes_only_one_requirement_and_keeps_history(self):
        case = revised_case()
        doc = self.execute(case)
        self.assertEqual(doc["summary"], case["expect"])
        self.assertEqual(doc["data"]["history_state"], "compared")
        self.assertEqual([r["change"] for r in doc["rows"]], ["unchanged", "unchanged", "changed"])
        changed, = doc["data"]["changes"]
        self.assertEqual((changed["requirement_id"], changed["before"]["state"], changed["after"]["state"]),
                         ("Y03", "conflict", "traced"))
        self.assertEqual(len(changed["before"]["bases"]), 2)
        self.assertEqual(len(changed["after"]["bases"]), 2)
        self.assertEqual(_line(doc, "Y03")["confirmation"]["record"], "BB-Y03-01")
        self.assertEqual(_line(doc, "Y03")["bases"][0]["record_source"], "demo-a-index@I01#3")

    def test_choice_does_not_confirm_an_exception(self):
        case = revised_case(confirm_exception=False)
        doc = self.execute(case)
        self.assertEqual(doc["summary"], case["expect"])
        self.assertEqual((_line(doc, "Y03")["state"], _line(doc, "Y03")["bases"][0]["state"]),
                         ("pending", "exception_pending"))
        self.assertEqual(_line(doc, "Y02")["state"], "traced")

    def test_wrong_confirming_person_date_scope_or_edition_keeps_conflict(self):
        for patch in (dict(confirmed_by="Khác chủ trì"), dict(confirmed_on="2026-07-25"),
                      dict(requirement_scope="B-K4"), dict(requirement_revision="Q02")):
            case = revised_case()
            case["assets"]["demo-y03-confirmation"].update(patch)
            with self.subTest(patch=patch):
                doc = self.execute(case)
                self.assertEqual((doc["summary"]["conflicts"], _line(doc, "Y03")["confirmation"]["status"]),
                                 (1, "mismatch"))
                self.assertTrue(all(_line(doc, key)["state"] == "traced" for key in ("Y01", "Y02")))
        case = revised_case()
        case["assets"]["demo-y03-confirmation"]["bases"][0]["edition"] = "R04"
        self.assertEqual(_line(self.execute(case), "Y03")["state"], "conflict")

    def test_declared_metadata_access_does_not_read_locator_index(self):
        case = cases()[TOOL]
        case["assets"][CATALOGUE][1]["access"] = "metadata"
        doc = self.execute(case)
        refs = {item["id"] for item in doc["trace"]["sources"]}
        self.assertNotIn("demo-b-index", refs)
        basis, = _line(doc, "Y02")["bases"]
        self.assertEqual((basis["state"], basis["locator"], basis["access"]), ("metadata_hold", None, "metadata"))
        self.assertEqual(_line(doc, "Y01")["state"], "traced")

    def test_superseded_wrong_jurisdiction_and_missing_dates_are_local(self):
        for patch, state in ((dict(jurisdiction="ZZ"), "outside_scope"),
                             (dict(effective=None), "metadata_hold"),
                             (dict(checked_on="2026-07-25"), "metadata_hold"),
                             (dict(transition="review"), "metadata_hold"),
                             (dict(superseded_by="next-basis"), "metadata_hold")):
            with self.subTest(patch=patch):
                case = cases()[TOOL]
                case["assets"][CATALOGUE][1].update(patch)
                doc = self.execute(case)
                self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], state)
                self.assertEqual(_line(doc, "Y01")["state"], "traced")

    def test_index_rights_dates_and_requirement_locator_are_distinct_checks(self):
        for patch, state in ((dict(read_authorized=False), "unauthorized_index"),
                             (dict(as_of="2026-07-25"), "index_mismatch"),
                             (dict(amendment="A2"), "index_mismatch"),
                             (dict(scope="C"), "index_mismatch")):
            with self.subTest(patch=patch):
                case = cases()[TOOL]
                case["assets"]["demo-b-index"].update(patch)
                doc = self.execute(case)
                self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], state)
                self.assertIsNone(_line(doc, "Y02")["bases"][0]["locator"])
                self.assertEqual(_line(doc, "Y01")["state"], "traced")

    def test_locator_metadata_must_match_revision_date_scope_unit_and_reviewer(self):
        for patch, state in ((dict(requirement_revision="Q02"), "missing_locator"),
                             (dict(confirmed_on="2026-07-25"), "locator_mismatch"),
                             (dict(scope="B-K3"), "locator_mismatch"),
                             (dict(unit="m"), "locator_mismatch"),
                             (dict(reviewer="Người khác"), "locator_mismatch")):
            with self.subTest(patch=patch):
                case = cases()[TOOL]
                case["assets"]["demo-b-index"]["locators"][0].update(patch)
                doc = self.execute(case)
                self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], state)
                self.assertEqual(_line(doc, "Y01")["state"], "traced")

    def test_closed_metadata_schema_excludes_text_and_private_url(self):
        case = cases()[TOOL]
        case["assets"]["demo-b-index"]["locators"][0]["body"] = "SYNTHETIC_BODY_MARKER"
        doc = self.execute(case)
        self.assertNotIn(b"SYNTHETIC_BODY_MARKER", encode(doc))
        self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], "invalid_index")
        case = cases()[TOOL]
        case["assets"][CATALOGUE][1]["source"] = "https://example.invalid/standards?key=SYNTHETIC_TOKEN"
        doc = self.execute(case)
        self.assertNotIn(b"SYNTHETIC_TOKEN", encode(doc))
        self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], "private_reference")

    def test_replacement_register_flags_only_rows_using_the_replaced_entry(self):
        case = cases()[TOOL]
        new = deepcopy(case["assets"][MATRIX])
        new.update(revision="M02", previous_matrix_id=MATRIX, catalog_id=CATALOGUE + "-next")
        case["assets"][MATRIX + "-next"] = new
        case["args"]["project_rules_id"] = MATRIX + "-next"
        candidate_a, candidate_b = deepcopy(case["assets"][CATALOGUE])
        candidate_b.update(edition="R04", source="register:basis-b-r04")
        case["assets"][CATALOGUE + "-next"] = [candidate_a, candidate_b]
        doc = self.execute(case)
        self.assertEqual([r["change"] for r in doc["rows"]], ["unchanged", "changed", "changed"])
        self.assertEqual([r["requirement_id"] for r in doc["data"]["changes"]], ["Y02", "Y03"])
        self.assertEqual(_line(doc, "Y02")["bases"][0]["state"], "edition_mismatch")

    def test_unrelated_register_revision_preserves_an_existing_confirmation(self):
        case = revised_case()
        previous_id = case["args"]["project_rules_id"]
        case["args"]["project_rules_id"] = MATRIX + "-m03"
        new = deepcopy(case["assets"][previous_id])
        new.update(revision="M03", previous_matrix_id=previous_id, catalog_id=CATALOGUE + "-revised")
        case["assets"][MATRIX + "-m03"] = new
        a, b = deepcopy(case["assets"][CATALOGUE])
        third = dict(b, id="unrelated-basis", source="register:unrelated-basis")
        case["assets"][CATALOGUE + "-revised"] = [a, b, third]
        doc = self.execute(case)
        self.assertEqual((doc["summary"]["traced"], doc["summary"]["changed"]), (3, 0))
        self.assertEqual(_line(doc, "Y03")["confirmation"]["status"], "confirmed")
        case["assets"][CATALOGUE + "-revised"][0]["source"] = "register:updated-basis-a"
        doc = self.execute(case)
        self.assertEqual(_line(doc, "Y03")["confirmation"]["status"], "mismatch")
        self.assertEqual(_line(doc, "Y02")["change"], "unchanged")

    def test_missing_prior_matrix_does_not_take_away_verified_current_rows(self):
        case = cases()[TOOL]
        case["assets"][MATRIX]["previous_matrix_id"] = "absent-prior"
        doc = self.execute(case)
        self.assertEqual(doc["data"]["history_state"], "missing")
        self.assertEqual(doc["summary"]["traced"], 2)
        self.assertEqual([r["change"] for r in doc["rows"]], ["uncompared"] * 3)

    def test_duplicate_locator_blocks_its_requirement_only(self):
        case = cases()[TOOL]
        locators = case["assets"]["demo-a-index"]["locators"]
        locators.append(dict(locators[0]))
        doc = self.execute(case)
        self.assertEqual(_line(doc, "Y01")["bases"][0]["state"], "ambiguous_locator")
        self.assertEqual(_line(doc, "Y02")["state"], "traced")

    def test_request_cannot_override_index_ids_or_anchor(self):
        for patch in (dict(licensed_asset_id="demo-b-index"), dict(candidate_id="demo-basis-b"), dict(scope="C")):
            case = cases()[TOOL]
            case["args"].update(patch)
            with self.subTest(patch=patch), self.assertRaisesRegex(ValueError, "STD_MATRIX_REQUEST_MISMATCH"):
                self.execute(case)


if __name__ == "__main__":
    unittest.main()
