"""Compare pasted rows, CLI previews and local evidence on fictional input."""
import csv
from datetime import date
from hashlib import sha256
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from examples.workbench.commercial import _advance, _contract, _qs
from servers import ledger, runtime, storage, table_intake, workbench_input
from tests.test_site_design import MemoryProject


class TableIntake(unittest.TestCase):
    def setUp(self):
        self.ctx = MemoryProject()
        self.addCleanup(self.ctx.connection.close)
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        sample = _advance()
        header = sample["assets"][sample["args"]["source_id"]]
        self.row = header["vouchers"][0]
        header["vouchers"] = []
        self.args = self.prepare("site_advance_review", "vouchers", header, self.row,
                                 dict(amount_vnd="integer", date="date", confirmed="boolean"),
                                 dict(column=None, fields=["amount_vnd"], rule="identity",
                                      **{"from": "VND", "to": "VND"}))

    @staticmethod
    def prepare(tool, table, header, row, kinds, unit):
        return dict(tool=tool, table=table, source_name="batch.csv", authorized=True, revision="R02",
                    project=header["project"], as_of=header["as_of"][:10], template_json=json.dumps(header),
                    columns=[dict(source=k, target=k, type=kinds.get(k, "text"), nullable=False) for k in row],
                    units=[unit])

    def source(self, **change):
        row = self.row | change
        if self.args["source_name"].endswith(".json"):
            return dict(self.args, data=json.dumps([row]))
        buf = StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(row))
        writer.writeheader()
        writer.writerow({k: str(v).lower() if type(v) is bool else v for k, v in row.items()})
        return dict(self.args, data=buf.getvalue())

    def pasted(self, args):
        return runtime.run(self.ctx, "review_table_import", args)

    def preview(self, args, *, manifest=False, path=None):
        source = self.root / args["source_name"]
        packet, mapping = self.root / "packet.json", self.root / "map.json"
        header = json.loads(args["template_json"])
        config = dict(profile="workbench-input-v1", tool=args["tool"], asset="draft", path=path or [args["table"]],
                      project=args["project"], as_of=args["as_of"], columns=args["columns"], units=args["units"],
                      source=dict(name=source.name, authorized=True, revision="R02", sheet=None))
        if "number_format" in args:
            config["number_format"] = args["number_format"]
        if source.suffix == ".xlsx":
            source.write_bytes(args["data"])
            config["source"]["sheet"] = "Sheet"
        else:
            source.write_bytes(args["data"].encode("utf-8"))
        packet.write_bytes(storage.encode(dict(tool=args["tool"], args=dict(source_id="draft"),
                                               assets=dict(draft=header))))
        if manifest:
            table = {k: v for k, v in config.items() if k not in ("profile", "tool", "project", "as_of")}
            table.update(name="charges", key=["ref"], recipient="QS", depends_on=[])
            table["source"]["sha256"] = sha256(source.read_bytes()).hexdigest()
            config = dict(profile="workbench-manifest-v1", tool=args["tool"], mode="sample", project=args["project"],
                          as_of=args["as_of"], period_start="2026-07-01", revision="R02", reason="test",
                          required=["charges"], tables=[table], previous=None,
                          template_sha256=sha256(packet.read_bytes()).hexdigest())
            mapping.write_bytes(storage.encode(config))
            return workbench_input.run(packet, manifest=mapping)
        mapping.write_bytes(storage.encode(config))
        return workbench_input.run(packet, mapping, source)

    def rejected(self, args, code, column=None):
        with self.assertRaises(ValueError) as error:
            self.pasted(args)
        msg = runtime.safe_error(error.exception)
        self.assertIn(code, msg)
        preview = self.preview(args)
        self.assertFalse(preview["valid"])
        issue = preview["errors"][0]
        self.assertEqual(issue["error"], code)
        if column:
            line = 2 if args["source_name"].endswith(".csv") else 1
            self.assertEqual((issue["row"], issue["column"]), (line, column))
            self.assertIn(f"dòng {line}, cột {column}", msg)
            self.assertIn(issue["hint"], msg)
        self.assertEqual(self.ctx.connection.execute("SELECT COUNT(*) FROM assets").fetchone()[0], 0)

    def test_ungrouped_vnd_only_in_csv_and_json(self):
        for source in ("batch.csv", "batch.json"):
            self.args["source_name"] = source
            for literal in ("200.000", "30.000", "1.500", "30.000.000", "30,000,000", "30000000.00"):
                with self.subTest(source=source, literal=literal):
                    self.rejected(self.source(amount_vnd=literal), "INTEGER_SEPARATOR_NOT_ALLOWED", "amount_vnd")
        numeric = self.source()
        numeric["data"] = numeric["data"].replace("30000000", "30.000")
        self.rejected(numeric, "INTEGER_SEPARATOR_NOT_ALLOWED", "amount_vnd")
        good = self.source(amount_vnd="30000000")
        self.assertEqual(self.preview(good)["first"]["mapped"]["amount_vnd"], 30_000_000)
        result = runtime.run(self.ctx, good["tool"], dict(source_id=self.pasted(good)["source_id"]))
        self.assertEqual({item["key"]: item["value"] for item in result["metrics"]}["issued_vnd"], 30_000_000)

    def quantities(self):
        header = _qs()
        self.row = header["records"][0]
        header["records"] = []
        self.args = self.prepare("qs_period_review", "records", header, self.row,
                                 dict(quantity="decimal", unit="unit", date="date", accepted="boolean"),
                                 dict(column="unit", fields=["quantity"], rule="identity",
                                      **{"from": "m3", "to": "m3"}))

    def test_quantity_requires_unambiguous_source(self):
        self.quantities()
        for literal in ("1.500", "1,500", "200.000"):
            self.rejected(self.source(quantity=literal), "AMBIGUOUS_DECIMAL_SEPARATOR", "quantity")
        for literal, result in (("1500", "1500"), ("1.5", "1.5"), ("1.2340", "1.234")):
            args = self.source(quantity=literal)
            self.assertEqual(self.preview(args)["first"]["mapped"]["quantity"], result)
            asset = self.ctx.json(self.pasted(args)["source_id"])
            self.assertEqual(asset["records"][0]["quantity"], result)

    def test_declared_separators_on_pasted_csv_and_json(self):
        vi = dict(decimal=",", thousands=".")
        dot = dict(decimal=".", thousands=None)
        for name in ("batch.csv", "batch.json"):
            self.args.update(number_format=vi, source_name=name)
            args = self.source(amount_vnd="30.000.000")
            self.assertEqual(self.preview(args)["first"]["mapped"]["amount_vnd"], 30_000_000)
            self.assertEqual(self.ctx.json(self.pasted(args)["source_id"])["vouchers"][0]["amount_vnd"], 30_000_000)
            with self.assertRaisesRegex(ValueError, "INTEGER_SEPARATOR_NOT_ALLOWED"):
                self.pasted(self.source(amount_vnd="30.000,00"))
        self.quantities()
        for name in ("batch.csv", "batch.json"):
            self.args.update(source_name=name)
            for fmt, value, expected in ((vi, "1.500", "1500"), (vi, "12,5", "12.5"), (dot, "1.500", "1.5"),
                                         (vi, "-0", "0"), (vi, "1.234.567,890", "1234567.89")):
                args = dict(self.source(quantity=value), number_format=fmt)
                result = self.pasted(args)
                self.assertEqual(self.preview(args)["first"]["mapped"]["quantity"], expected)
                self.assertEqual(self.ctx.json(result["source_id"])["records"][0]["quantity"], expected)
            for value in ("1.50", "12.34.567", "1,5.00", "12,5,0", "1234.567", "1..500"):
                with self.assertRaisesRegex(ValueError, "INVALID_NUMBER_GROUPING.*cột quantity"):
                    self.pasted(dict(self.source(quantity=value), number_format=vi))
        for value in (1.234, 12.125, 0.125, 1234.567):
            result = self.pasted(dict(self.source(quantity=value), number_format=vi))
            self.assertEqual(self.ctx.json(result["source_id"])["records"][0]["quantity"], str(value))

    def test_csv_grouping_hint_is_not_an_exponent_error(self):
        self.quantities()
        args = self.source(quantity="1.234.567")
        self.rejected(args, "UNDECLARED_NUMBER_GROUPING", "quantity")
        for manifest in (True, False):
            issue, = self.preview(args, manifest=manifest)["errors"]
            self.assertEqual((issue["row"], issue["column"]), (2, "quantity"))
            self.assertIn("ngăn nghìn", issue["hint"])
            self.assertNotIn("số mũ", issue["hint"])
        declared = dict(args, number_format=dict(decimal=",", thousands="."))
        self.assertEqual(self.preview(declared)["first"]["mapped"]["quantity"], "1234567")
        receipt = self.pasted(declared)
        self.assertEqual(self.ctx.json(receipt["source_id"])["records"][0]["quantity"], "1234567")

    def test_ambiguous_format_and_nonfinite_json_values_have_no_draft(self):
        self.quantities()
        self.args["source_name"] = "batch.json"
        self.args["number_format"] = dict(decimal=".", thousands=".")
        self.rejected(self.source(quantity="1.500"), "INVALID_NUMBER_FORMAT")
        self.args.pop("number_format")
        for value in (float("nan"), float("inf"), float("-inf")):
            self.rejected(self.source(quantity=value), "INVALID_NUMBER", "quantity")
        with self.assertRaisesRegex(ValueError, "INVALID_NUMBER · dòng 2, cột quantity"):
            self.pasted(dict(self.args, data=json.dumps([self.row, dict(self.row, quantity=float("nan"))])))

    def test_wrong_quantity_mapping_stops_csv_json_and_nested_contract_at_preview(self):
        self.quantities()
        for name in ("batch.csv", "batch.json"):
            self.args["source_name"] = name
            args = self.source(quantity="12.375")
            args["number_format"] = dict(decimal=".", thousands=None)
            self.assertTrue(self.preview(args, manifest=True)["valid"])
            for literal in ("300.000", "1.250"):
                columns = [dict(c, type="text") if c["target"] in ("quantity", "unit") else c
                           for c in args["columns"]]
                bad = dict(self.source(quantity=literal), units=[], columns=columns)
                code = "EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS"
                self.rejected(bad, code)
                fixture = _contract()
                contract = fixture["assets"][fixture["args"]["source_id"]]
                nested = dict(bad, template_json=json.dumps(contract), tool="contract_period_review")
                for item, path in ((bad, None), (nested, ["qs", "records"])):
                    for manifest in (True, False):
                        preview = self.preview(item, manifest=manifest, path=path)
                        self.assertFalse(preview["valid"])
                        self.assertIsNone(preview["written"])
                        self.assertEqual((preview["rows"], preview["errors"][0]["error"]), (0, code))

    def test_exponent_and_fractional_vnd_have_precise_locations(self):
        self.args["source_name"] = "batch.json"
        for source, code in (("2e5", "EXPECTED_PLAIN_DECIMAL"), ("300000.5", "FRACTIONAL_INTEGER")):
            args = self.source()
            args["data"] = args["data"].replace("30000000", source)
            self.rejected(args, code, "amount_vnd")
            issue, = self.preview(args, manifest=True)["errors"]
            self.assertEqual((issue["row"], issue["column"], issue["error"]), (1, "amount_vnd", code))

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("defusedxml"), "Requires openpyxl defusedxml")
    def test_xlsx_preview_and_manifest_keep_machine_types_and_reject_text_mapping(self):
        from openpyxl import Workbook

        def sheet(**values):
            book = Workbook()
            book.active.append(list(self.row))
            book.active.append(list((self.row | values).values()))
            data = BytesIO()
            book.save(data)
            book.close()
            return dict(self.args, data=data.getvalue(), source_name="batch.xlsx")

        money = sheet(amount_vnd=300000.5)
        self.quantities()
        good = sheet(quantity=12.125)
        wrong = sheet(quantity="300.000")
        wrong["units"] = []
        wrong["columns"] = [dict(c, type="text") if c["target"] in ("quantity", "unit") else c
                            for c in wrong["columns"]]
        for manifest in (True, False):
            result = self.preview(good, manifest=manifest)
            self.assertTrue(result["valid"], result)
            issue, = self.preview(money, manifest=manifest)["errors"]
            self.assertEqual((issue["row"], issue["column"], issue["error"]), (2, "amount_vnd", "FRACTIONAL_INTEGER"))
            issue, = self.preview(wrong, manifest=manifest)["errors"]
            self.assertEqual(issue["error"], "EXPECTED_TABLE_QUANTITIES_AND_AMOUNTS")

    def test_money_rejects_scale_conversion_and_wrong_identity(self):
        for rule, a, b in (("kg_to_t", "kg", "t"), ("identity", "kg", "kg")):
            self.args["units"][0].update(rule=rule, **{"from": a, "to": b})
            self.rejected(self.source(), "EXPECTED_VND_IDENTITY")

    def test_exact_replay_and_quota_even_in_read_only(self):
        self.assertEqual(self.ctx.mode, "read_only")
        self.assertIn("declaration", table_intake.definition()["description"])
        with patch.object(storage, "MAX_PASTED_DRAFTS", 2):
            original = self.source()
            receipt = self.pasted(original)
            changed = self.pasted(dict(original, revision="R03"))
            self.assertNotEqual(receipt["source_id"], changed["source_id"])
            for _ in range(5):
                self.assertEqual(self.pasted(original), receipt)
            with self.assertRaisesRegex(ValueError, "PASTED_DRAFT_LIMIT"):
                self.pasted(self.source(amount_vnd=1))
        self.assertEqual(self.ctx.connection.execute("SELECT COUNT(*) FROM assets").fetchone()[0], 2)

    def test_unicode_template_and_formula_headers(self):
        args = self.source()
        header = json.loads(args["template_json"])
        for change, code in (
            (dict(data="\ud800"), "INVALID_UNICODE"),
            (dict(template_json=json.dumps(dict(header, extra="\ud800"))), "INVALID_UNICODE"),
            (dict(template_json=json.dumps(header | {"=A1": "x"})), "INVALID_COLUMN_NAMES"),
            (dict(template_json=json.dumps(dict(header, extra=[dict(note=" =A1")]))), "FORMULA_LIKE_CELL"),
            (dict(template_json=json.dumps(dict(header, note="＠A1"))), "FORMULA_LIKE_CELL"),
            (dict(data=args["data"].replace("ref", "=A1")), "INVALID_COLUMN_NAMES"),
            (dict(data=args["data"].replace(",", ";")), "CSV_USE_COMMA_DELIMITER"),
            (dict(data=args["data"].replace(",", "\t")), "CSV_USE_COMMA_DELIMITER"),
        ):
            with self.assertRaises(ValueError) as exc:
                self.pasted(args | change)
            self.assertIn(code, runtime.safe_error(exc.exception))
        csv_data = ";".join(ledger.headers("vn-site-qa-qc")).encode()
        with self.assertRaisesRegex(ValueError, "CSV_USE_COMMA_DELIMITER"):
            ledger.audit(csv_data, "vn-site-qa-qc", date(2026, 7, 24))

    def test_rule_and_report_errors_include_position(self):
        scope = dict(jurisdiction="DEMO", edition="01")
        data = self.ctx.put("json", [dict(subject="A")])
        rule = dict(id="R1", field="a", op="min", value=1, source="sample", unit="m")
        for item, expected in ((dict(rule, id="."), "INVALID_ID.*id.*2"),
                               (dict(rule, id="R2", value="unknown"), "INVALID_NUMBER.*value.*2")):
            spec = self.ctx.put("json", dict(scope, rules=[rule, item]))
            with self.assertRaisesRegex(ValueError, expected):
                runtime.run(self.ctx, "design_check_rules", dict(scope, rulepack_id=spec, model_id=data))
        row = dict(subject="A", rule="R", detail="one", outcome="pass")
        for change, code in ((dict(rule="."), "INVALID_ID.*rule.*2"), (dict(detail=""), "BAD_EVIDENCE.*detail.*2")):
            with self.assertRaisesRegex(ValueError, code):
                self.ctx.report([row, row | change])
