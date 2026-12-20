"""Offline CSI checks using synthetic extracts only."""
from copy import deepcopy
import csv
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest

from examples.workbench.csi import _Fixture, cases, import_args
from servers.csi_review import contracts, review
from servers.storage import Project, encode


IMPORT = "csi_tables_import"
AUDIT = "csi_model_audit"
COMPARE = "csi_results_compare"
TRANSFER = "structural_revision_reconcile"


def _excel(rows):
    from openpyxl import Workbook
    book = Workbook()
    book.active.append(list(rows[0]))
    for row in rows:
        book.active.append(list(row.values()))
    buffer = BytesIO()
    book.save(buffer)
    book.close()
    return buffer.getvalue()


def _csv(rows):
    text = StringIO()
    writer = csv.DictWriter(text, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8-sig")


class CSIReview(unittest.TestCase):
    def setUp(self):
        self.jobs = cases()
        self.assets = {}
        for job in self.jobs.values():
            self.assets.update(job["assets"])
        self.rules = self.assets["compare-01"]
        self.received = self.assets["received-01"]
        self.source = self.assets["etabs-k04"]
        self.config = self.assets["columns-01"]

    def call(self, name=TRANSFER, **kwargs):
        args = dict(self.jobs[name]["args"], **kwargs)
        result = review(name, args, _Fixture(self.assets))
        encode(result)
        return result

    def reimport(self):
        self.assets["csi-k04"] = self.call(IMPORT)

    def project(self):
        tmp = TemporaryDirectory(prefix=".test-csi-")
        self.addCleanup(tmp.cleanup)
        return Project(tmp.name)

    def test_standalone_and_closed_contracts(self):
        self.assertEqual(set(self.jobs), set(contracts()))
        for name, job in self.jobs.items():
            schema = contracts()[name][2]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(set(schema["required"]), set(job["args"]))
            self.assertEqual(schema["properties"].keys(), job["args"].keys())
            result = review(name, job["args"], _Fixture(job["assets"]))
            self.assertEqual(job["expect"], result["summary"])

    def test_project_full_chain(self):
        for fmt, dump in [("xlsx", _excel), ("csv", _csv), ("json", encode)]:
            if fmt == "xlsx" and not (find_spec("openpyxl") and find_spec("defusedxml")):
                continue
            ctx = self.project()
            for key, value in self.assets.items():
                if key in ("etabs-k04", "etabs-k05", "received-01"):
                    ctx.put(fmt, dump(value), key)
                elif not key.startswith("csi-"):
                    ctx.put("json", value, key)
            for revision in ("K04", "K05"):
                imported = review(IMPORT, import_args(revision), ctx)
                self.assertEqual(imported["summary"], self.jobs[IMPORT]["expect"])
                self.assertEqual(imported["data"]["source_sha256"],
                                 ctx.inspect("etabs-" + revision.lower())["sha256"])
                self.assertIn("UniqueName", imported["data"]["headers"])
                ctx.put("json", dict(imported, trace=[]), "csi-" + revision.lower())
            for name in (AUDIT, COMPARE, TRANSFER):
                result = review(name, self.jobs[name]["args"], ctx)
                self.assertEqual(result["summary"], self.jobs[name]["expect"])
                ctx.report([{k: r[k] for k in ("subject", "detail", "rule", "outcome")} for r in result["rows"]])

    def test_d3_width_match_does_not_clear_revision(self):
        rows = self.call(AUDIT)["rows"]
        section = next(r for r in rows if r["rule"] == "csi_section")
        self.assertEqual((section["model_mm"], section["drawing_mm"]), (350, 350))
        issue = next(r for r in rows if r["rule"] == "csi_revision")
        self.assertEqual((issue["subject"], issue["sheet"], issue["outcome"]), ("D3", "S-203", "warning"))
        self.assertIn("K04 → K05", issue["detail"])
        self.assertIn("Lỗ mở", issue["detail"])

    def test_ambiguous_force_is_blocked_before_scaling(self):
        for fmt, dump in (("json", encode), ("csv", _csv), ("xlsx", _excel)):
            if fmt == "xlsx" and not (find_spec("openpyxl") and find_spec("defusedxml")):
                continue
            ctx = self.project()
            ctx.put("json", self.assets["units-01"], "units-01")
            ctx.put("json", self.config, "columns-01")
            for literal in ("1.250", "300.000"):
                raw = dump([dict(self.source[0], value=literal)])
                key = ctx.put(fmt, raw)
                args = dict(import_args("K04"), source_id=key)
                line = 1 if fmt == "json" else 2
                with self.assertRaisesRegex(ValueError, f"AMBIGUOUS_DECIMAL_SEPARATOR.*dòng {line}, cột value"):
                    review(IMPORT, args, ctx)
            spec = dict(decimal=",", thousands=".")
            mapping = ctx.put("json", dict(self.config, number_format=spec))
            result = review(IMPORT, dict(args, mapping_id=mapping), ctx)
            self.assertEqual(result["rows"][0]["value"], "300000")
            if fmt != "csv":
                key = ctx.put(fmt, dump([dict(self.source[0], value=-12.125)]))
                result = review(IMPORT, dict(args, source_id=key), ctx)
                self.assertEqual(result["rows"][0]["value"], "-12.125")

    def test_c04_delta_and_provenance(self):
        rows = self.call()["rows"]
        self.assertEqual([r["delta"] for r in rows], [0, 0, 0, 15])
        self.assertEqual([rows[-1][k] for k in ("subject", "source_value", "source_unit", "target_value",
                                               "target_unit", "source", "destination")],
                         ["C04", "435000", "N", "450", "kN", "etabs-k04#5", "received-01#5"])
        self.assertIn("+15 kN", rows[-1]["detail"])
        self.assertEqual(self.call(COMPARE)["rows"][-1]["delta"], 5)

    def test_missing_sign_axis_units_combo_tolerance_or_source(self):
        for key in ("signs", "axes_confirmed", "to_axis", "combinations", "tolerance", "units", "source"):
            with self.subTest(key=key):
                prior = self.rules.pop(key)
                rows = self.call()["rows"]
                self.assertEqual(len(rows), 4)
                self.assertTrue(all(r["outcome"] == "unknown" and r["delta"] is None for r in rows))
                self.assertEqual((rows[-1]["source_value"], rows[-1]["target_value"]), ("435000", "450"))
                self.rules[key] = prior

    def test_unconfirmed_or_invalid_conventions(self):
        for patch in [dict(axes_confirmed="yes"), dict(signs={"Fz": True}), dict(signs={"Fz": 0}),
                      dict(tolerance={"kN": -1}), dict(units={"Fz": "mm"})]:
            self.assets["compare-02"] = dict(self.rules, **patch)
            self.assertEqual(self.call(comparison_id="compare-02")["summary"]["unresolved"], 4)

    def test_unmatched_conditions_preserve_independent_rows(self):
        for key, value in [("combination", "U02"), ("mode", "envelope"), ("step", "max"),
                           ("station", "head"), ("axis", "Global reversed"), ("level", "L2"),
                           ("revision", "K05"), ("scope_id", "block-c"), ("grid", "A/1"),
                           ("unit", "kN·m"), ("value", ""), ("value", "NaN"), ("value", True)]:
            with self.subTest(key=key):
                original = self.received[-1]
                self.received[-1] = dict(original, **{key: value})
                result = self.call()
                self.assertEqual(result["summary"], dict(matched=3, differences=0, unresolved=1))
                self.assertIsNone(result["rows"][-1]["delta"])
                self.received[-1] = original

    def test_signed_reactions_and_inclusive_tolerance(self):
        self.received[-1]["value"] = -450
        self.rules["signs"]["Fz"] = -1
        self.rules["tolerance"]["kN"] = "15.0"
        result = self.call()["rows"][-1]
        self.assertEqual((result["delta"], result["outcome"]), (-15, "pass"))
        self.rules["tolerance"]["kN"] = "14.999"
        self.rules["number_format"] = dict(decimal=".", thousands=None)
        self.assertEqual(self.call()["rows"][-1]["outcome"], "fail")

    def test_tolerance_allows_unambiguous_three_digit_text(self):
        for value in ("0.005", "0.250", "0.500", "1234.560", "12345.001"):
            self.rules["tolerance"]["kN"] = value
            self.assertEqual(self.call()["rows"][-1]["tolerance"], float(value))

    def test_tolerance_requires_explicit_separators_for_ambiguous_text(self):
        self.rules["tolerance"]["kN"] = "300.000"
        with self.assertRaisesRegex(ValueError, r"^AMBIGUOUS_DECIMAL_SEPARATOR · tolerance\.kN$"):
            self.call()
        self.rules["number_format"] = dict(decimal=",", thousands=".")
        self.assertEqual(self.call()["rows"][-1]["tolerance"], 300000)
        self.rules["tolerance"]["kN"] = 12.125
        self.assertEqual(self.call()["rows"][-1]["tolerance"], 12.125)

    def test_moment_and_force_are_distinct(self):
        self.source[-2].update(component="Mx", unit="N·mm", value=435000000)
        self.assets["units-01"]["Mx"] = "N·mm"
        self.received[-1].update(component="Mx", unit="kN·m")
        self.rules["signs"]["Mx"] = 1
        self.rules["units"]["Mx"] = "kN·m"
        self.rules["tolerance"]["kN·m"] = 0
        self.reimport()
        row = self.call()["rows"][-1]
        self.assertEqual((row["unit"], row["delta"]), ("kN·m", 15))

    def test_mapped_combinations_multiple_steps_and_zero(self):
        self.rules["combinations"]["U01"] = "DEST"
        for r in self.received:
            r["combination"] = "DEST"
        self.source.append(dict(self.source[0], step="2", value=0))
        self.received.insert(0, dict(self.received[0], step="2", value=0))
        self.reimport()
        result = self.call()
        self.assertEqual(result["summary"]["matched"], 4)
        self.assertEqual(result["rows"][-1]["delta"], 0)

    def test_duplicates_are_not_summed(self):
        self.source.append(dict(self.source[0]))
        self.reimport()
        self.assertTrue(any(r["rule"] == "csi_duplicate" for r in self.call(AUDIT)["rows"]))
        result = self.call()
        self.assertEqual(result["summary"], dict(matched=2, differences=1, unresolved=3))
        self.assertTrue(all(r["delta"] is None for r in result["rows"] if r["subject"] == "C01"))

    def test_unconfirmed_or_duplicate_member_key(self):
        mappings = self.assets["member-01"]["rows"]
        mappings[3]["confirmed"] = False
        self.assertEqual(self.call()["summary"]["differences"], 0)
        mappings[3]["confirmed"] = True
        mappings.append(deepcopy(mappings[3]))
        self.assertEqual(self.call()["summary"]["differences"], 0)
        mappings.pop()
        mappings[0].update(target_id="C04", target_element_id="R4")
        self.assertEqual(self.call()["summary"]["matched"], 2)
        self.assertEqual(self.call()["summary"]["differences"], 0)

    def test_model_inputs_and_missing_result(self):
        self.assets["drawings-01"]["rows"][0].update(level="L3", material="M-02")
        self.assets["basis-01"]["mass_source"] = "MS02"
        self.source[0].update(table="Log", value="W01")
        self.config["tables"]["Log"] = "warning"
        self.reimport()
        rows = self.call(AUDIT)["rows"]
        outcomes = {r["rule"]: r["outcome"] for r in rows}
        self.assertEqual(outcomes["csi_mass"], "warning")
        self.assertEqual(outcomes["csi_record"], "warning")
        self.assertEqual(outcomes["csi_missing_result"], "unknown")
        self.assertEqual(outcomes["csi_section"], "fail")

    def test_profiles_require_product_specific_fields(self):
        for product, additions in [("SAFE", dict(point="P-04")),
                                   ("SAP2000", dict(node_i="I01", node_j="J02")),
                                   ("CSiBridge", dict(alignment="A1", span="S1", stage="01"))]:
            with self.subTest(product=product):
                mapping = deepcopy(self.config)
                mapping.update(product=product)
                self.assets["custom-map"] = mapping
                self.assets["custom-table"] = [dict(self.source[0])]
                args = dict(product=product, mapping_id="custom-map", source_id="custom-table")
                self.assertEqual(self.call(IMPORT, **args)["summary"]["unresolved"], 1)
                mapping["columns"].update({k: k for k in additions})
                self.assets["custom-table"][0].update(additions)
                self.assertEqual(self.call(IMPORT, **args)["summary"]["imported"], 1)
                self.assets["csi-k04"] = self.call(IMPORT, **args)
                self.assets["custom-received"] = [dict(self.received[0], **additions)]
                self.assertEqual(self.call(receiving_table_id="custom-received")["summary"]["matched"], 1)
                self.assets["custom-received"][0][next(iter(additions))] = "different"
                self.assertEqual(self.call(receiving_table_id="custom-received")["summary"]["unresolved"], 1)

    def test_wrong_version_profile_headers_and_unsupported_table(self):
        for override in (dict(product="SAFE"), dict(version="demo-02"), dict(scope_id="other")):
            with self.assertRaisesRegex(ValueError, "PROFILE"):
                self.call(IMPORT, **override)
        self.source[0]["table"] = "Unmapped"
        self.assertEqual(self.call(IMPORT)["summary"]["imported"], 4)
        self.config["columns"]["member_id"] = "Missing"
        with self.assertRaisesRegex(ValueError, "COLUMN"):
            self.call(IMPORT)

    def test_bridge_stages_with_identical_station_are_separate(self):
        self.config.update(product="CSiBridge")
        self.config["columns"].update(alignment="alignment", span="span", stage="stage")
        self.assets["etabs-k04"] = [dict(self.source[0], alignment="Tr1", span="A", stage=i)
                                    for i in ("01", "02")]
        self.assets["received-01"] = [dict(self.received[0], alignment="Tr1", span="A", stage=i)
                                      for i in ("02", "01")]
        self.assets["csi-k04"] = self.call(IMPORT, product="CSiBridge")
        result = self.call()
        self.assertEqual(result["summary"], dict(matched=2, differences=0, unresolved=0))
        self.assertEqual(result["rows"][0]["destination"], "received-01#3")

    def test_integrity_and_run_identity(self):
        with self.assertRaisesRegex(ValueError, "INCOMPATIBLE"):
            self.call(COMPARE, after_id="csi-k04")
        self.assets["csi-k04"]["data"]["records"][0]["value"] = "1000"
        with self.assertRaisesRegex(ValueError, "CHANGED"):
            self.call()
        self.reimport()
        self.source[0]["value"] = 1000
        with self.assertRaisesRegex(ValueError, "CHANGED"):
            self.call()

    def test_excel_formula_and_repeated_csv_headers(self):
        ctx = self.project()
        for key, value in self.jobs[IMPORT]["assets"].items():
            ctx.put("json", value, key)
        self.source[0]["value"] = "=1+1"
        cases = [("csv", b"table,table\na,b\n")]
        if find_spec("openpyxl") and find_spec("defusedxml"):
            cases.append(("xlsx", _excel(self.source)))
        for fmt, raw in cases:
            key = ctx.put(fmt, raw)
            with self.assertRaises(ValueError):
                review(IMPORT, dict(import_args("K04"), source_id=key), ctx)
