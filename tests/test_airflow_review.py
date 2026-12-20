"""R28 · Independent totals, reading evidence and transfer of the actual connection review."""
from copy import deepcopy
from hashlib import sha256
import unittest

from examples.workbench import airflow_review as examples
from servers import airflow_review
from servers.storage import encode


HEADER = dict(project="DEMO", scope="B", as_of="2026-07-31", mode="sample")


def evaluate(tables):
    original = deepcopy(tables)
    result = airflow_review.review("R28", HEADER, tables)
    if tables != original:
        raise AssertionError("MUTATED_AIRFLOW_SOURCES")
    return result


class AirflowTests(unittest.TestCase):
    def setUp(self):
        self.spec = examples.cases()["R28"]
        self.tables = self.spec["revised"][0]

    def test_packages_match_assertions(self):
        for stage in ("base", "invalid", "revised"):
            tables, expected = self.spec[stage]
            result = evaluate(tables)
            for path, target in expected.items():
                value = result
                for part in path.split("."):
                    value = value[int(part) if part.isdecimal() else part]
                self.assertEqual(value, target, (stage, path))
            self.assertEqual(result["rows"][2]["subject"], "D03")
            self.assertEqual(result["rows"][2]["measured_lps"], 50)
            for row in result["rows"]:
                self.assertTrue(row["recipient"])
                for name, ref in row["links"]:
                    self.assertIn(ref, {r["id"] for r in tables[name]})
        missing = evaluate(self.spec["invalid"][0])
        self.assertEqual(missing["data"]["rechecks"][0]["subject"], "D01")
        self.assertIsNone(missing["data"]["branches"][0]["measured_lps"])
        self.assertEqual(missing["data"]["branches"][0]["subtotal_measured_lps"], 100)
        self.assertEqual(missing["rows"][1]["outcome"], "pass")

    def test_signed_differences_do_not_cancel(self):
        a, b, _ = self.tables["readings"]
        a.update(flow=94)
        b.update(flow=381.6)
        result = evaluate(self.tables)
        self.assertEqual([r["delta_lps"] for r in result["rows"]], [-6, 6, 0])
        self.assertEqual([r["outcome"] for r in result["rows"]], ["fail", "fail", "pass"])
        branch = result["data"]["branches"][0]
        self.assertEqual((branch["design_lps"], branch["measured_lps"], branch["delta_lps"]), (200, 200, 0))
        self.assertEqual((branch["outside"], branch["outcome"]), (2, "fail"))
        self.assertEqual([r["subject"] for r in result["data"]["rechecks"]], ["D01", "D02"])
        self.tables["tolerances"][0].update(limit=18, unit="m³/h")
        a.update(flow=95)
        b.update(flow=378)
        self.assertEqual(evaluate(self.tables)["summary"]["matched"], 3)
        b.update(flow=378.000001)
        self.assertEqual(evaluate(self.tables)["summary"]["outside"], 1)

    def test_missing_or_wrong_reading_is_not_averaged(self):
        for key, wrong in dict(ticket="", line="", mode="", date="2026-08-01", instrument=None,
                               issue="A", equipment="EQ-02", level="L2", direction="return", branch="B-SA2",
                               system="SA2", point="D03", project="OTHER", scope="A", flow=True, unit="m³/s").items():
            with self.subTest(key=key):
                tables = deepcopy(self.tables)
                tables["readings"][0][key] = wrong
                result = evaluate(tables)
                self.assertEqual(result["rows"][0]["outcome"], "unknown")
                self.assertIsNone(result["rows"][0]["delta_lps"])
                self.assertEqual(result["summary"]["matched"], 2)
        for value in (-0.1, "100", None, False):
            self.tables["readings"][0].update(flow=value)
            self.assertEqual(evaluate(self.tables)["summary"]["held"], 1)
        self.tables["readings"][0].update(flow=100, date="2026-07-21")
        self.assertEqual(evaluate(self.tables)["summary"]["held"], 1)

    def test_held_tolerance_or_wrong_evidence(self):
        for table, field, value, count in (
                ("tolerances", "confirmed", 1, 2), ("tolerances", "unit", "m3/h", 2),
                ("tolerances", "ref", "", 2), ("tolerances", "mode", "OTHER", 2),
                ("tolerances", "date", "2026-07-25", 2), ("tolerances", "limit", -1, 2),
                ("design", "unit", "lpm", 1), ("design", "point", "D99", 1),
                ("design", "element", "UID-D02", 1), ("design", "date", "bad", 1),
                ("connections", "outcome", "fail", 1), ("connections", "schedule_issue", "A", 1),
                ("connections", "model_issue", "A", 1), ("connections", "sheet_issue", "A", 1),
                ("connections", "sheet", "M-201", 1), ("connections", "schedule_value", 342, 1),
                ("connections", "location", "L2", 1), ("connections", "model_unit", "m³/h", 1),
                ("connections", "sources", "F@B#1 | F@B#2 | G@B#1", 1),
                ("connections", "result_id", "orphan", 1)):
            with self.subTest(table=table, field=field):
                tables = deepcopy(self.tables)
                tables[table][0][field] = value
                doc = evaluate(tables)
                self.assertEqual(doc["summary"]["held"], count)
                self.assertEqual(doc["rows"][2]["outcome"], "pass")

    def test_duplicate_records_and_orphans(self):
        for name, held in (("readings", 1), ("design", 2), ("connections", 1)):
            tables = deepcopy(self.tables)
            tables[name].append(dict(tables[name][0], id="REPEATED"))
            result = evaluate(tables)
            self.assertEqual(result["summary"]["held"], held)
            self.assertEqual(result["data"]["branches"][0]["subtotal_measured_lps"], 100)
            self.assertIsNone(result["data"]["branches"][0]["measured_lps"])
        self.tables["readings"][0].update(line="02")
        self.assertEqual(evaluate(self.tables)["summary"]["held"], 2)
        self.tables["readings"][0].update(design_id="not-found", line="01")
        doc = evaluate(self.tables)
        self.assertEqual((doc["summary"]["unlinked"], doc["summary"]["held"]), (1, 1))
        self.tables["readings"].append(dict(self.tables["readings"][0]))
        with self.assertRaisesRegex(ValueError, "AIRFLOW_DUPLICATE_ID"):
            evaluate(self.tables)
        self.tables.pop("connections")
        with self.assertRaisesRegex(ValueError, "AIRFLOW_TABLES"):
            evaluate(self.tables)

    def test_same_terminal_two_modes_two_independent_totals(self):
        t = self.tables
        t["design"].append(dict(t["design"][0], id="D01-L", mode="LOW", tolerance_id="T-LOW",
                                flow=60, rated_flow=100, rated_unit="L/s"))
        t["readings"].append(dict(t["readings"][0], id="PT-LOW", mode="LOW", design_id="D01-L",
                                  flow=59, ticket="TAB-L1-LOW"))
        t["tolerances"].append(dict(t["tolerances"][0], id="T-LOW", mode="LOW", ref="TAB-LOW"))
        result = evaluate(t)
        self.assertEqual(result["summary"]["matched"], 4)
        branches = {(b["equipment"], b["mode"]): b for b in result["data"]["branches"]}
        self.assertEqual(branches["EQ-01", "NORMAL"]["measured_lps"], 200)
        self.assertEqual(branches["EQ-01", "LOW"]["measured_lps"], 59)
        self.assertEqual(branches["EQ-02", "NORMAL"]["measured_lps"], 50)

    def test_real_hub_handoff(self):
        for stage, changed, total in (("base", False, 190), ("invalid", True, None), ("revised", True, 200)):
            pair = examples.run(stage)
            connection, airflow = pair["connection"], pair["airflow"]
            self.assertEqual(connection["summary"]["matched"], 3)
            self.assertEqual(airflow["data"]["branches"][0]["measured_lps"], total)
            self.assertEqual(airflow["data"]["branches"][1]["measured_lps"], 50)
            self.assertEqual(connection["rows"][0]["sheet_issue"], "B" if changed else "A")
            self.assertEqual(connection["rows"][2]["sheet_issue"], "A")
            for source, row in zip(connection["rows"], airflow["rows"], strict=True):
                self.assertEqual(row["connection_id"], pair["connection_id"])
                self.assertEqual(row["connection_sha256"], sha256(encode(connection)).hexdigest())
                self.assertEqual(row["connection_sources"], source["sources"])
                self.assertEqual(row["sheet"], source["sheet"])
                self.assertEqual(row["element"], source["element"])
                self.assertEqual({r["table"] for r in row["evidence_rows"]},
                                 {"connections", "design", "tolerances", "readings"})
        offset = examples.run(offset=True)["airflow"]
        self.assertEqual(offset["summary"]["outside"], 2)
        self.assertEqual([r["delta_lps"] for r in offset["rows"]], [-6, 6, 0])
