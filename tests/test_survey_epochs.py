"""R21/R22 · Independent signed closure and as-built checks, stale and missing evidence."""
from copy import deepcopy
import unittest

from examples.workbench import survey_epochs as demo
from servers.survey_epochs import review


HEADER = dict(project="DEMO", scope="B", mode="sample", as_of="2026-07-31")


def evaluate(t):
    return review("R21" if "routes" in t else "R22", HEADER, t)


class SurveyEpochs(unittest.TestCase):
    def setUp(self):
        self.specs = demo.cases()

    def tables(self, code, stage="revised"):
        return deepcopy(self.specs[code][stage][0])

    def test_demonstrations_and_evidence(self):
        for code, spec in self.specs.items():
            for stage in ("base", "invalid", "revised"):
                with self.subTest(code=code, stage=stage):
                    tables, expected = spec[stage]
                    old = deepcopy(tables)
                    result = evaluate(tables)
                    self.assertEqual(old, tables)
                    for path, target in expected.items():
                        item = result
                        for key in path.split("."):
                            item = item[int(key) if key.isdecimal() else key]
                        self.assertEqual(item, target, path)
                    failed = [r for r in result["rows"] if r["subject"] == spec["key"] and r["outcome"] != "pass"]
                    self.assertEqual(len(failed), int(stage == "invalid"))
                    for r in result["rows"]:
                        self.assertTrue(r["recipient"] and r["links"])
                        for table, key in r["links"]:
                            self.assertIn(key, {line["id"] for line in tables[table]})

    def test_signed_result_and_limit_boundary(self):
        tables = self.tables("R21", "invalid")
        doc = evaluate(tables)
        first, other = doc["rows"]
        self.assertEqual([s["difference_m"] for s in first["station_rows"]], [0.5, 0.506])
        self.assertEqual((first["measured_m"], first["expected_m"], first["closure_mm"]), (1.006, 1, 6))
        self.assertEqual((first["outcome"], other["outcome"], other["closure_mm"]), ("fail", "pass", 3))
        for back, error, state in ((1.504, 4, "pass"), (1.496, -4, "pass"), (1.495, -5, "fail")):
            tables["readings"][1]["back"] = back
            row = evaluate(tables)["rows"][0]
            self.assertEqual((row["closure_mm"], row["outcome"]), (error, state))

    def test_lost_station_broken_chain_or_duplicated_reading(self):
        for field, value in (("order", 1), ("order", True), ("station", "T01"), ("start_point", "TP-X"),
                             ("end_point", "BM9"), ("fore", -1), ("unit", "mm"), ("epoch", "E9"),
                             ("authorization", ""), ("ref", "SRC-L1-01")):
            with self.subTest(field=field):
                t = self.tables("R21")
                t["readings"][1][field] = value
                result = evaluate(t)
                self.assertIsNone(result["rows"][0]["closure_mm"])
                self.assertEqual(result["rows"][1]["closure_mm"], 3)
        t = self.tables("R21")
        t["readings"].pop(1)
        row = evaluate(t)["rows"][0]
        self.assertIsNone(row["measured_m"])
        self.assertEqual((row["break_at"], len(row["station_rows"])), ("T02", 1))
        t = self.tables("R21")
        t["readings"].append(dict(t["readings"][0], id="DUP"))
        self.assertIsNone(evaluate(t)["rows"][0]["closure_mm"])

    def test_fit_point_and_missing_tolerance(self):
        for k, v in (("fit_points", ["TP-L1"]), ("tolerance", -1), ("tolerance_unit", "m"),
                     ("tolerance_ref", None), ("confirmed", False), ("stations", ["T01", "T01"])):
            t = self.tables("R21")
            t["routes"][0][k] = v
            self.assertEqual(evaluate(t)["rows"][0]["outcome"], "unknown", k)

    def test_actual_station_date_and_exact_text_point(self):
        base = self.tables("R22")
        doc = evaluate(base)
        self.assertEqual([r["point"] for r in doc["rows"]], ["P7", "007", "7", "P8"])
        self.assertEqual([r.get("x_m") for r in doc["rows"]], [10.003, 30.001, 50.001, None])
        for field, value in (("station", "T99"), ("at", "2026-07-21T10:00:00+07:00"),
                             ("at", "2026-07-20T10:00:00Z"), ("vertical", "OTHER"),
                             ("horizontal", "OTHER"), ("zone", "B5"), ("unit", "mm"),
                             ("instrument", "INST-2"), ("log_id", "LOG-T01-E1"), ("axes", "YXZ"),
                             ("drawing", "KT-03"), ("design_revision", "D"), ("height_difference", False)):
            with self.subTest(field=field):
                t = self.tables("R22")
                t["observations"][1][field] = value
                rows = evaluate(t)["rows"]
                self.assertEqual([r["outcome"] for r in rows], ["unknown", "pass", "pass", "unknown"])
                self.assertIsNone(rows[0]["dz_mm"])
        base["observations"][3]["subject"] = "7"
        rows = evaluate(base)["rows"]
        self.assertIsNone(rows[1]["dz_mm"])
        self.assertIsNone(rows[2]["dz_mm"])

    def test_missing_or_overlapping_instrument_log(self):
        t = self.tables("R22")
        t["logs"][2]["entries"][0]["at"] = "2026-07-20T10:01:00+07:00"
        self.assertIsNone(evaluate(t)["rows"][0]["dz_mm"])
        t = self.tables("R22")
        t["logs"][2]["end"] = "2026-07-20T10:00:00+07:00"
        self.assertIsNone(evaluate(t)["rows"][0]["dz_mm"])
        t = self.tables("R22")
        t["logs"][2]["instrument"] = "INST-2"
        self.assertEqual(evaluate(t)["summary"]["compared"], 0)
        t = self.tables("R22")
        t["stations"].append(dict(t["stations"][2], id="CORR"))
        self.assertEqual(evaluate(t)["summary"]["compared"], 2)

    def test_benchmark_revision_impacts_only_linked_objects(self):
        changed = demo.changed_benchmark()
        routes = evaluate(changed["R21"])
        points = evaluate(changed["R22"])
        self.assertEqual(routes["data"]["benchmarks"], points["data"]["benchmarks"])
        self.assertEqual([r["height_m"] for r in points["data"]["benchmarks"] if r["benchmark"] == "BM1"],
                         [100, 100.01])
        self.assertEqual(routes["data"]["impact"],
                         dict(stations=["T01"], routes=["L1"], points=[], dossiers=["HS-L1"]))
        self.assertEqual(points["data"]["impact"],
                         dict(stations=["T01"], routes=[], points=["P7"], dossiers=["BB-P7"]))
        route = routes["rows"][0]
        self.assertEqual((route["prior_datum_closure_mm"], route["expected_m"], route["closure_mm"]), (2, 0.99, 12))
        point = points["rows"][0]
        self.assertEqual((point["dx_mm"], point["dy_mm"], point["dz_mm"]), (3, -2, 11))
        self.assertEqual((point["previous"]["z_m"], point["prior_datum_z_m"], point["z_m"]),
                         (102.002, 102.001, 102.011))
        for code, new in (("R21", routes), ("R22", points)):
            self.assertEqual(new["rows"][1:], evaluate(self.tables(code))["rows"][1:])

    def test_stale_reference_cannot_apply_changed_benchmark(self):
        t = demo.changed_benchmark()["R22"]
        t["observations"][1]["benchmark_revision"] = "A"
        result = evaluate(t)
        self.assertIsNone(result["rows"][0]["dz_mm"])
        self.assertEqual(result["data"]["impact"]["dossiers"], ["BB-P7"])
        for field, value in (("revision", "A"), ("previous_id", "BM2-E1"), ("change_ref", ""),
                             ("confirmed_at", "2026-07-20T15:00:00+07:00"), ("project", "OTHER"),
                             ("unit", "mm"), ("confirmed", 1), ("vertical", "MIXED")):
            t = demo.changed_benchmark()["R22"]
            t["benchmarks"][2][field] = value
            result = evaluate(t)
            self.assertIsNone(result["rows"][0]["dz_mm"], field)
            self.assertEqual(result["rows"][1]["dz_mm"], 1)
            self.assertNotIn("BM1-E2", [r["id"] for r in result["data"]["benchmarks"]])

    def test_identity_and_missing_tables(self):
        t = self.tables("R21")
        t["logs"].append(dict(t["logs"][0]))
        with self.assertRaisesRegex(ValueError, "SURVEY_DUPLICATE_ID"):
            evaluate(t)
        t.pop("benchmarks")
        with self.assertRaisesRegex(ValueError, "SURVEY_EPOCH_TABLES"):
            evaluate(t)
