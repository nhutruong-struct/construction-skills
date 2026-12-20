"""Independent CS-FM-1 checks. All mutations and the simulated register stay in memory."""
from copy import deepcopy
import csv
from hashlib import sha256
import io
import json
import unittest
from unittest.mock import Mock, patch

from examples.handover import trial
from servers import fm_exchange as fm, handover_review as review


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    csv.writer(stream, lineterminator="\n").writerows(rows)
    return stream.getvalue().encode()


class HandoverAudit(unittest.TestCase):
    def setUp(self):
        self.packet = trial.sample()
        self.model = self.packet["model"]
        self.req = self.packet["requirements"]
        self.tables = self.model["tables"]
        self.components = self.tables["Component"]

    def blocked(self, packet, *codes):
        results = trial.evaluate(packet)
        self.assertEqual(results["cobie"]["issues"], results["fm"]["issues"])
        for result in results.values():
            self.assertIs(result["complete"], False)
            self.assertIsNone(result["package"])
            self.assertEqual(result["invalid"], len(result["issues"]))
            self.assertGreater(result["invalid"], 0)
            self.assertTrue(set(codes) <= {i["code"] for i in result["issues"]}, result["issues"])
        return results["fm"]["issues"]

    def test_fixture_source_and_outcomes(self):
        raw = (trial.HERE / "equipment.ifc").read_bytes()
        for doc in self.packet.values():
            self.assertEqual(doc["source_sha256"], sha256(raw).hexdigest())
        for row in self.components:
            self.assertEqual(raw.count(("'" + row["ifc_guid"] + "'").encode()), 1)
        cases = trial.cases()
        counts = {"base": (0, 0), "keys": (7, 0), "missing": (4, 0), "drift": (3, 0), "expired": (0, 1)}
        self.assertEqual(set(cases), set(counts))
        for key, (errors, warnings) in counts.items():
            for profile in ("cobie", "fm"):
                result = cases[key]["output"][profile]
                self.assertEqual((result["invalid"], len(result["warnings"])), (errors, warnings))
                self.assertEqual(result["package"] is None, bool(errors))

    def test_sample_checks_the_actual_ifc_bytes(self):
        load = trial._load
        with patch.object(trial, "_load", side_effect=lambda p: load(p) + (b" " if p.suffix == ".ifc" else b"")):
            with self.assertRaisesRegex(ValueError, "HANDOVER_SOURCE_HASH"):
                trial.sample()

    def test_unordered_join_retains_documents_ids_units_and_source(self):
        for rows in self.tables.values():
            rows.reverse()
        self.req["expected"].reverse()
        before = deepcopy(self.packet)
        result = trial.evaluate(self.packet)
        self.assertEqual(self.packet, before)
        self.assertEqual(result["cobie"]["package"]["tables"], self.tables)
        package = result["fm"]["package"]
        self.assertIs(package["review_only"], True)
        self.assertEqual(package["fingerprints"], {k: digest(v) for k, v in before.items()})
        self.assertEqual(package["count"], 3)
        for n, row in enumerate(package["assets"], 1):
            suffix = f"{n:03d}"
            required = self.req["expected"][-n]
            self.assertEqual({k: row[k] for k in required}, required)
            self.assertEqual(row["asset_id"], "AS-" + suffix)
            self.assertEqual((row["manual"], row["warranty"]), ("OM-" + suffix, "BH-" + suffix))
            self.assertEqual((row["manual_revision"], row["warranty_revision"]), ("A01", "A01"))
            self.assertEqual((row["level_name"], row["facility_name"]), ("L01", "CS-HN"))
            self.assertEqual(row["model_number"], "CS-" + row["type_name"])
            for key in ("project_id", "source_id", "source_sha256", "revision", "observed_on"):
                self.assertEqual(row[key], self.model[key])
            self.assertEqual(row["effective_on"], self.req["effective_on"])

    def test_mutable_results_are_independent_from_inputs_and_evidence(self):
        packet = trial.sample("expired")
        before = deepcopy(packet)
        for report in trial.evaluate(packet).values():
            package = report["package"]
            package["fingerprints"]["model"] = "changed"
            package["warnings"][0]["code"] = "changed"
            if "tables" in package:
                package["tables"]["System"][0]["component_names"].clear()
            else:
                package["assets"][0]["serial"] = "changed"
            self.assertEqual(report["fingerprints"]["model"], digest(before["model"]))
            self.assertEqual(report["warnings"][0]["code"], "EXPIRED")
            self.assertEqual(packet, before)

    def test_project_source_and_facility_boundaries(self):
        for section in self.packet:
            with self.subTest(section=section), self.assertRaisesRegex(ValueError, "SCOPE_MISMATCH"):
                packet = deepcopy(self.packet)
                packet[section]["project_id"] = "other"
                trial.evaluate(packet)
        for field, value in (("source_id", "mep-demo"), ("source_sha256", "a" * 64), ("revision", "R04")):
            packet = deepcopy(self.packet)
            packet["requirements"][field] = value
            issues = self.blocked(packet, "SOURCE_MISMATCH")
            self.assertEqual([i["field"] for i in issues], [field])
        self.req["facility_name"] = "cs-hn"
        self.blocked(self.packet, "FACILITY_SCOPE")

    def test_malformed_source_and_enumerations(self):
        cases = {"source_sha256": ("0" * 64, "A" * 64, "1" * 63, None),
                 "revision": ("R..3", "R" * 65, "Đ", "../A", {}), "effective_on": ("20260231", "2026-02-29"),
                 "units": (["kWh"], ["L/s", "L/s"], [], [True]), "categories": (["PUMP", "pump"], [{}]),
                 "expected": ([], None, [self.req["expected"][0]] * 501)}
        for field, values in cases.items():
            for n, value in enumerate(values):
                with self.subTest(field=field, n=n), self.assertRaises(ValueError):
                    packet = deepcopy(self.packet)
                    packet["requirements"][field] = value
                    trial.evaluate(packet)

    def test_malformed_columns_and_cells_in_every_table(self):
        for table, rows in self.tables.items():
            packet = deepcopy(self.packet)
            packet["model"]["tables"][table] = []
            self.blocked(packet, "EMPTY_TABLE")
            for field in rows[0]:
                for value in (None, [], {}, 1, ""):
                    with self.subTest(table=table, field=field, value=value):
                        packet = deepcopy(self.packet)
                        packet["model"]["tables"][table][0][field] = value
                        errors = self.blocked(packet, "UNVERIFIED" if field == "verified" else "INVALID_VALUE")
                        self.assertIn((table, 2, field), [(i["table"], i["line"], i["field"]) for i in errors])
                with self.subTest(table=table, missing=field), self.assertRaisesRegex(ValueError, "INVALID_FIELDS"):
                    packet = deepcopy(self.packet)
                    del packet["model"]["tables"][table][0][field]
                    trial.evaluate(packet)

    def test_case_collisions_and_ambiguous_expected_keys(self):
        for table, rows in self.tables.items():
            for field in (("name", "asset_id", "fm_id", "serial", "ifc_guid") if table == "Component" else ("name",)):
                with self.subTest(table=table, field=field):
                    packet = deepcopy(self.packet)
                    value = rows[0][field]
                    duplicate = value if field == "ifc_guid" else value.lower()
                    packet["model"]["tables"][table].append({**rows[-1], field: duplicate})
                    issues = self.blocked(packet, "DUPLICATE_KEY")
                    lines = [i["line"] for i in issues if i["code"] == "DUPLICATE_KEY" and i["field"] == field]
                    self.assertEqual(lines, [2, len(rows) + 2])
        for field in ("asset_id", "fm_id", "ifc_guid"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "AMBIGUOUS_SCOPE"):
                packet = deepcopy(self.packet)
                rows = packet["requirements"]["expected"]
                value = rows[0][field]
                rows[1][field] = value if field == "ifc_guid" else value.lower()
                trial.evaluate(packet)

    def test_ifc_guid_case_distinguishes_devices_but_must_match_each_requirement(self):
        a, b = self.components[1:]
        b["ifc_guid"] = a["ifc_guid"].swapcase()
        errors = self.blocked(self.packet, "ASSET_MISMATCH")
        self.assertEqual([i["field"] for i in errors], ["ifc_guid"])
        self.req["expected"][1]["ifc_guid"] = b["ifc_guid"]
        package = trial.evaluate(self.packet)["fm"]["package"]
        self.assertTrue(fm.compare(package, fm.export(package))["matched"])
        for invalid in ("0" * 22, "4" + "A" * 21, "1" + "A" * 20, "2" + "A" * 20 + "-"):
            b["ifc_guid"] = invalid
            self.blocked(self.packet, "INVALID_VALUE")

    def test_expected_set_is_exact_even_when_counts_match(self):
        self.components[1]["asset_id"] = "as-001"
        errors = self.blocked(self.packet, "UNEXPECTED_ASSET", "MISSING_ASSET")
        self.assertEqual({(i["table"], i["line"]) for i in errors}, {("Component", 3), ("Expected", 2)})

    def test_expected_rows_require_all_fields_in_their_declared_types(self):
        for field in self.req["expected"][0]:
            for change in ("absent", "wrong_type"):
                with self.subTest(field=field, change=change), self.assertRaises(ValueError):
                    packet = deepcopy(self.packet)
                    row = packet["requirements"]["expected"][0]
                    if change == "absent":
                        del row[field]
                    else:
                        row[field] = [row[field]]
                    trial.evaluate(packet)
        self.req["expected"][0]["unit"] = "kW"
        with self.assertRaisesRegex(ValueError, "INVALID_EXPECTATION"):
            trial.evaluate(self.packet)

    def test_references_are_exact_and_cardinalities_are_enforced(self):
        for table, field in (("Level", "facility_name"), ("Space", "level_name"), ("Document", "component_name"),
                             ("Component", "space_name"), ("Component", "type_name")):
            packet = deepcopy(self.packet)
            row = packet["model"]["tables"][table][0]
            row[field] = row[field].lower()
            self.blocked(packet, "BROKEN_REFERENCE")
        self.tables["System"][0]["component_names"].extend(["F-01", "P-01"])
        self.tables["Document"].append(dict(self.tables["Document"][0], name="SECOND"))
        self.blocked(self.packet, "DUPLICATE_LINK", "SYSTEM_LINK", "DOCUMENT_LINK")

    def test_correctly_formed_but_wrong_relationships_and_classification(self):
        self.components[0].update(space_name="PUMP-ROOM", type_name="P-CIR")
        self.tables["Type"][0]["category"] = "OTHER"
        self.tables["System"][0]["name"] = "SYS-NEW"
        errors = self.blocked(self.packet, "CATEGORY", "ASSET_MISMATCH")
        self.assertEqual({i["field"] for i in errors}, {"category", "space_name", "type_name", "system_name"})

    def test_calendar_boundaries_and_warning_only_expiry(self):
        fan = self.components[0]
        fan.update(installed_on="2024-02-29", warranty_until=self.req["effective_on"])
        self.assertEqual(trial.evaluate(self.packet)["fm"]["warnings"], [])
        fan.update(installed_on=self.model["observed_on"], warranty_until=self.model["observed_on"])
        result = trial.evaluate(self.packet)["fm"]
        self.assertTrue(result["complete"])
        self.assertEqual(result["warnings"][0]["code"], "EXPIRED")
        self.assertEqual(result["package"]["assets"][-1]["warranty_until"], "2026-05-06")
        fan["installed_on"] = self.req["effective_on"]
        self.blocked(self.packet, "NOT_INSTALLED", "WARRANTY_DATES")
        fan["installed_on"] = "2026-02-29"
        self.req["effective_on"] = "2026-05-05"
        self.blocked(self.packet, "INVALID_VALUE", "FUTURE_SOURCE")

    def test_capacity_is_positive_canonical_decimal_with_explicit_unit(self):
        for value in ("0.000001", "999999999999.999999"):
            self.components[0]["capacity"] = self.req["expected"][-1]["capacity"] = value
            self.assertTrue(trial.evaluate(self.packet)["fm"]["complete"])
        for value in (0.1, "0", "-1", "+1", "1.", ".1", "1.0", "01", "1,1", "1e3", "1.0000001", "1" * 13):
            with self.subTest(value=value):
                self.components[0]["capacity"] = value
                self.blocked(self.packet, "INVALID_VALUE")
        self.components[0].update(capacity="12.5", unit="kW")
        self.blocked(self.packet, "UNIT", "ASSET_MISMATCH")
        self.req["units"].append("kW")
        self.req["expected"][-1].update(capacity="12.5", unit="kW")
        self.assertTrue(trial.evaluate(self.packet)["fm"]["complete"])

    def test_run_never_stores_an_incomplete_package(self):
        for key in ("keys", "missing", "drift", "expired"):
            ctx = Mock(project="demo-vn")
            packet = trial.sample(key)
            ctx.kind.return_value = "json"
            ctx.read.side_effect = lambda k: json.dumps(packet[k]).encode()
            ctx.report.side_effect = list
            result = review.run(ctx, dict(model_id="model", requirements_id="requirements", profile="fm"))
            if key == "expired":
                ctx.put.assert_called_once()
                self.assertIs(result["package_id"], ctx.put.return_value)
            else:
                ctx.put.assert_not_called()
                self.assertIsNone(result["package_id"])
            self.assertEqual(result["report_id"][0]["outcome"], "pass" if key == "expired" else "fail")
        with self.assertRaisesRegex(ValueError, "DISTINCT_SOURCE"):
            review.run(ctx, dict(model_id="model", requirements_id="model", profile="fm"))

    def test_full_scope_and_limits(self):
        component = self.components[0]
        expected = self.req["expected"][-1]
        self.tables["Component"] = []
        self.tables["Document"] = []
        self.tables["System"] = [dict(name="SYS-A", component_names=[])]
        self.req["expected"] = []
        for n in range(1, 501):
            name = f"F-{n}"
            ids = dict(asset_id=f"A{n}", fm_id=f"F{n}", ifc_guid=f"{n:022d}")
            self.tables["Component"].append(dict(component, name=name, serial=f"S{n}", **ids))
            self.req["expected"].append(dict(expected, **ids))
            self.tables["System"][0]["component_names"].append(name)
            for kind in ("manual", "warranty"):
                ref = f"{kind}-{n}"
                self.tables["Document"].append(dict(name=ref, component_name=name, kind=kind,
                                                    reference=ref, revision="A"))
        package = trial.evaluate(self.packet)["fm"]["package"]
        raw = fm.export(package)
        self.assertEqual(fm.compare(package, raw)["received"], 500)
        with self.assertRaisesRegex(ValueError, "FM_INVALID_TABLE"):
            fm.parse(raw + raw.splitlines(keepends=True)[1])
        for table in ("Component", "Document"):
            packet = deepcopy(self.packet)
            packet["model"]["tables"][table].append(self.tables[table][0])
            with self.assertRaisesRegex(ValueError, "TABLE_LIMIT"):
                trial.evaluate(packet)


class FMExchangeAudit(unittest.TestCase):
    def setUp(self):
        packet = trial.sample()
        packet["model"]["tables"]["Type"][0]["manufacturer"] = 'Hãng mẫu, "Việt Nam"'
        self.package = trial.evaluate(packet)["fm"]["package"]
        self.raw = fm.export(self.package)
        self.rows = list(csv.reader(io.StringIO(self.raw.decode("utf-8-sig"), newline=""), strict=True))

    def test_roundtrip_quoted_text_and_unordered_records(self):
        returned = csv_bytes([self.rows[0], *self.rows[:0:-1]])
        self.assertNotEqual(returned, self.raw)
        self.assertEqual(fm.parse(returned)[0]["manufacturer"], 'Hãng mẫu, "Việt Nam"')
        result = fm.compare(self.package, returned)
        self.assertEqual(result, dict(matched=True, expected=3, received=3, issues=[], sent=False,
                                      sha256=sha256(returned).hexdigest()))

    def test_simulated_register_preserves_values_and_reports_all_edits(self):
        result = trial.roundtrip()
        self.assertIs(result["simulated"], True)
        self.assertEqual(result["store"], "sqlite-memory")
        self.assertTrue(result["clean"]["matched"])
        self.assertFalse(result["changed"]["matched"])
        self.assertFalse(result["changed"]["sent"])
        self.assertCountEqual([(i["code"], i["field"]) for i in result["changed"]["issues"]],
                              [("FM_CHANGED", "unit"), ("FM_MISSING", "asset_id"),
                               ("FM_DUPLICATE", "asset_id"), ("FM_DUPLICATE", "asset_id")])

    def test_every_changed_cell_is_detected(self):
        self.assertEqual(len(self.rows[0]), 28)
        for column, field in enumerate(self.rows[0]):
            with self.subTest(field=field):
                rows = deepcopy(self.rows)
                old = rows[1][column]
                rows[1][column] = old.swapcase() if old.swapcase() != old else old + "0"
                result = fm.compare(self.package, csv_bytes(rows))
                self.assertFalse(result["matched"])
                if field == "asset_id":
                    self.assertCountEqual([i["code"] for i in result["issues"]], ["FM_EXTRA", "FM_MISSING"])
                else:
                    self.assertEqual(result["issues"], [dict(code="FM_CHANGED", field=field, line=2)])

    def test_case_collision_and_missing_records(self):
        rows = deepcopy(self.rows)
        key = rows[0].index("asset_id")
        rows[2][key] = rows[1][key].lower()
        result = fm.compare(self.package, csv_bytes(rows))
        self.assertCountEqual([i["code"] for i in result["issues"]],
                              ["FM_DUPLICATE", "FM_DUPLICATE", "FM_EXTRA", "FM_MISSING"])
        empty = fm.compare(self.package, csv_bytes(rows[:1]))
        self.assertFalse(empty["matched"])
        self.assertEqual([i["asset_id"] for i in empty["issues"]], ["AS-001", "AS-002", "AS-003"])

    def test_invalid_csv_headers_encoding_width_and_unsafe_cells(self):
        header, row = self.rows[:2]
        malformed = [b"", b"\xff", b"x" * (2 * 1024 ** 2 + 1), csv_bytes([header[::-1], row]),
                     csv_bytes([header, row[:-1]]), csv_bytes([header, row + ["extra"]]),
                     csv_bytes([header]) + b'"unclosed']
        for text in ("=1+1", "+123", "-1", "@value", " leading", "X\nY", "A" * 161, ""):
            malformed.append(csv_bytes([header, [text, *row[1:]]]))
        for n, data in enumerate(malformed):
            with self.subTest(n=n), self.assertRaises(ValueError):
                fm.compare(self.package, data)

    def test_changed_metadata_or_valid_looking_asset_invalidates_original_digest(self):
        package = self.package
        self.assertEqual(package["review_sha256"], digest({k: v for k, v in package.items() if k != "review_sha256"}))
        for key in tuple(package):
            with self.subTest(missing=key), self.assertRaises(ValueError):
                fm.export({k: v for k, v in package.items() if k != key})
        for field, value in (("count", True), ("review_only", 1), ("profile", "cobie"), ("unknown", "x"),
                             ("warnings", [{}]), ("review_sha256", "1" * 64)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                fm.export({**package, field: value})
        changed = deepcopy(package)
        changed["assets"][0]["capacity"] = "12.6"
        with self.assertRaisesRegex(ValueError, "FM_REVIEW_MISMATCH"):
            fm.export(changed)

    def test_invalid_row_cannot_be_accepted_by_recalculating_digest(self):
        other = self.package["assets"][1]
        invalid = {"project_id": "foreign", "source_id": "FOREIGN", "source_sha256": "a" * 64,
                   "revision": "R04", "observed_on": "2026-05-01", "effective_on": "2026-05-08",
                   "capacity": "0", "unit": "kWh", "installed_on": "2026-02-29", "warranty_until": "2025-03-01",
                   "verified": 1, "manual": "http://example", "ifc_guid": other["ifc_guid"]}
        for field in ("asset_id", "fm_id", "name", "serial"):
            invalid[field] = other[field].lower()
        for field, value in invalid.items():
            with self.subTest(field=field):
                altered = deepcopy(self.package)
                altered["assets"][0][field] = value
                del altered["review_sha256"]
                altered["review_sha256"] = digest(altered)
                with self.assertRaises(ValueError):
                    fm.export(altered)
                with self.assertRaises(ValueError):
                    fm.compare(altered, self.raw)

    def test_invalid_source_rejected_even_if_all_rows_agree(self):
        for field, value in (("project_id", "UPPER.CASE"), ("source_sha256", "0" * 64),
                             ("source_id", "M..P"), ("effective_on", "2026-05-05"),
                             ("observed_on", "2026-02-29")):
            with self.subTest(field=field):
                altered = deepcopy(self.package)
                altered[field] = value
                for row in altered["assets"]:
                    row[field] = value
                del altered["review_sha256"]
                altered["review_sha256"] = digest(altered)
                with self.assertRaises(ValueError):
                    fm.export(altered)
