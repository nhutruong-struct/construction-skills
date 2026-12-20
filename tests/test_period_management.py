"""Check the pure period workers and their synthetic acceptance packets."""

from copy import deepcopy
import unittest

from examples.workbench.period_management import cases
from servers.period_management import review
from servers.storage import encode, valid_id


HEADER = dict(profile="period-review", role_id="synthetic", project="DEMO", scope="B",
              revision="A", as_of="2026-07-31", mode="sample", sources=[])


def _record(rows, key):
    match, = (row for row in rows if row["subject"] == key)
    return match


def _inputs(code, phase="base"):
    return deepcopy(cases()[code][phase][0])


class PeriodManagement(unittest.TestCase):
    def execute(self, code, tables):
        original = deepcopy(tables)
        doc = review(code, HEADER, tables)
        self.assertEqual(tables, original)
        encode(doc)
        known = {key: {row["id"] for row in rows} for key, rows in tables.items()}
        keys = set()
        for row in doc["rows"]:
            valid_id(row["rule"])
            self.assertIsInstance(row["recipient"], str)
            self.assertTrue(row["recipient"].strip())
            self.assertTrue(row["links"])
            for table, asset in row["links"]:
                self.assertIn(asset, known[table])
            self.assertNotIn((row["subject"], row["rule"]), keys)
            keys.add((row["subject"], row["rule"]))
        return doc

    def test_nine_demo_packets_keep_the_unaffected_lines(self):
        for code, scenario in cases().items():
            for phase in ("base", "invalid", "revised"):
                with self.subTest(code=code, phase=phase):
                    tables, expected = scenario[phase]
                    doc = self.execute(code, tables)
                    for path, value in expected.items():
                        actual = doc
                        for segment in path.split("."):
                            actual = actual[int(segment)] if isinstance(actual, list) else actual[segment]
                        self.assertEqual(actual, value, path)
                    holds = [r["subject"] for r in doc["rows"] if r["outcome"] in {"unknown", "fail", "warning"}]
                    self.assertEqual(holds, [scenario["key"]] if phase == "invalid" else [])

    def test_r17_wrong_zone_revision_shift_unit_or_boolean_stays_on_one_certificate(self):
        for patch in (dict(zone="B9"), dict(work_revision="W03"), dict(certificate_issue="NT02"),
                      dict(shift="S2"), dict(work_day="2026-07-28"), dict(unit="m3"),
                      dict(quantity=True), dict(quantity=-1)):
            with self.subTest(patch=patch):
                tables = _inputs("R17")
                tables["allocations"][0].update(patch)
                doc = self.execute("R17", tables)
                held = _record(doc["rows"], "BB50")
                self.assertEqual(held["outcome"], "unknown")
                if patch.get("unit") == "m3":
                    self.assertIsNone(held["allocated_quantity"])
                    self.assertIsNone(held["difference"])
                self.assertEqual(_record(doc["rows"], "BB10")["verified_quantity"], 10)

    def test_r17_certificate_must_follow_the_work_and_respect_cutoff(self):
        for stamp in ("2026-07-28", "2026-08-01"):
            with self.subTest(stamp=stamp):
                tables = _inputs("R17")
                tables["certificates"][0]["accepted_on"] = stamp
                doc = self.execute("R17", tables)
                self.assertEqual(_record(doc["rows"], "BB50")["outcome"], "unknown")
                self.assertEqual(_record(doc["rows"], "BB10")["verified_quantity"], 10)

    def test_r17_duplicate_receipt_and_repeated_front_do_not_increase_acceptance(self):
        tables = _inputs("R17")
        tables["certificates"].append(dict(tables["certificates"][0], id="BB50-copy"))
        tables["allocations"].append(dict(tables["allocations"][0], id="PB-11", certificate_id="BB50-copy"))
        doc = self.execute("R17", tables)
        self.assertEqual(doc["summary"]["accepted_m2"], 10)
        self.assertEqual(doc["summary"]["held_certificates"], 2)
        self.assertIsNone(doc["data"]["fronts"][0]["accepted"])

    def test_r17_duplicate_crew_line_blocks_both_uses_without_averaging(self):
        tables = _inputs("R17")
        tables["fronts"][1]["crew_ref"] = tables["fronts"][0]["crew_ref"]
        doc = self.execute("R17", tables)
        self.assertEqual(_record(doc["rows"], "BB50")["outcome"], "unknown")
        self.assertEqual(_record(doc["rows"], "BB10")["outcome"], "pass")
        self.assertEqual(doc["data"]["by_unit"]["m2"]["reported"], 10)

    def test_r17_different_units_have_separate_totals(self):
        tables = _inputs("R17")
        for key in ("fronts", "certificates", "allocations"):
            tables[key][-1]["unit"] = "m3"
        doc = self.execute("R17", tables)
        self.assertEqual(doc["summary"]["accepted_m2"], 50)
        self.assertEqual(doc["data"]["by_unit"]["m3"]["accepted"], 10)

    def test_r19_answered_status_only_does_not_close_past_due_or_unassigned_work(self):
        doc = self.execute("R19", _inputs("R19"))
        self.assertEqual(doc["data"]["open_actions"], ["CV02", "CV03"])
        self.assertFalse(doc["data"]["closed_rfi"])
        history, = _record(doc["rows"], "CV02")["recipient_history"]
        self.assertEqual((history["previous"], history["recipient"], history["record"]),
                         ("Kỹ sư hiện trường", "Chỉ huy mũi B", "CH-02#2"))

    def test_r19_recipient_handoff_needs_prior_owner_and_explicit_date(self):
        for changes in (dict(from_owner="Khác"), dict(assigned_on="2026-08-01"), dict(confirmed=False)):
            with self.subTest(changes=changes):
                tables = _inputs("R19")
                tables["handoffs"][0].update(changes)
                doc = self.execute("R19", tables)
                self.assertEqual(_record(doc["rows"], "CV02")["outcome"], "unknown")
                self.assertEqual(_record(doc["rows"], "CV01")["state"], "completed")

    def test_r19_completion_before_response_or_duplicate_certificate_stays_open(self):
        for edits in (dict(completed_on="2026-07-24"), dict(record="XN-04"), dict(recipient="Người khác")):
            with self.subTest(edits=edits):
                tables = _inputs("R19")
                tables["completions"][0].update(edits)
                doc = self.execute("R19", tables)
                self.assertEqual(_record(doc["rows"], "CV01")["state"], "hold")
                self.assertIn("CV01", doc["data"]["open_actions"])

    def test_r19_completion_respects_actual_prerequisites(self):
        tables = _inputs("R19")
        tables["actions"][0]["depends_on"] = ["CV04"]
        self.assertEqual(self.execute("R19", tables)["summary"]["completed"], 2)
        tables["actions"][3]["depends_on"] = ["CV01"]
        doc = self.execute("R19", tables)
        self.assertEqual(doc["summary"]["completed"], 0)
        self.assertEqual([r["subject"] for r in doc["rows"] if r["outcome"] == "unknown"], ["CV01", "CV04"])

    def test_r20_zero_net_does_not_explain_unsubstantiated_switch(self):
        tables = _inputs("R20")
        tables["events"].clear()
        doc = self.execute("R20", tables)
        row = _record(doc["rows"], "GOI-A")
        self.assertEqual((row["net_change_vnd"], row["unexplained_actual_vnd"], row["unexplained_remaining_vnd"]),
                         (0, 500_000_000, -500_000_000))
        self.assertEqual(row["outcome"], "unknown")
        self.assertEqual(row["paid_between_vnd"], 50_000_000)

    def test_r20_scope_currency_revision_and_duplicate_period_block_local_comparison(self):
        for changes in (dict(zone="B9"), dict(unit="USD"), dict(price_basis="Sau thuế"), dict(issue="R07")):
            with self.subTest(changes=changes):
                tables = _inputs("R20")
                tables["forecasts"][1].update(changes)
                doc = self.execute("R20", tables)
                self.assertEqual(_record(doc["rows"], "GOI-A")["outcome"], "unknown")
                self.assertEqual(_record(doc["rows"], "GOI-B")["outcome"], "pass")
        tables = _inputs("R20")
        tables["forecasts"].append(dict(tables["forecasts"][1], id="GOI-A-clone"))
        self.assertEqual(_record(self.execute("R20", tables)["rows"], "GOI-A")["outcome"], "unknown")

    def test_r20_repeated_event_or_cash_receipt_cannot_change_the_total(self):
        tables = _inputs("R20", "revised")
        tables["events"].append(dict(tables["events"][1], id="PS-02-copy"))
        doc = self.execute("R20", tables)
        self.assertEqual(_record(doc["rows"], "GOI-A")["unexplained_vnd"], 200_000_000)
        self.assertEqual(doc["summary"]["verified_net_change_vnd"], 0)
        tables = _inputs("R20", "revised")
        tables["payments"].append(dict(tables["payments"][1], id="CT-06-copy"))
        row = _record(self.execute("R20", tables)["rows"], "GOI-A")
        self.assertEqual(row["forecast_state"], "explained")
        self.assertEqual((row["paid_between_vnd"], row["known_paid_vnd"]), (None, 200_000_000))

    def test_r20_missing_payment_coverage_is_not_zero(self):
        tables = _inputs("R20", "revised")
        tables["comparisons"][0]["payment_complete"] = False
        row = _record(self.execute("R20", tables)["rows"], "GOI-A")
        self.assertEqual(row["net_change_vnd"], 200_000_000)
        self.assertEqual((row["payment_state"], row["paid_after_vnd"], row["known_paid_vnd"]),
                         ("hold", None, 250_000_000))

    def test_malformed_tables_are_rejected(self):
        tables = _inputs("R17")
        del tables["allocations"]
        with self.assertRaisesRegex(ValueError, "PERIOD_MANAGEMENT_TABLES"):
            review("R17", HEADER, tables)
        tables = _inputs("R19")
        tables["actions"].append(dict(tables["actions"][0]))
        with self.assertRaisesRegex(ValueError, "PERIOD_MANAGEMENT_DUPLICATE_ID"):
            review("R19", HEADER, tables)


if __name__ == "__main__":
    unittest.main()
