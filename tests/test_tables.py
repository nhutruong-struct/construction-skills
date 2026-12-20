"""End-to-end table workers, using the real local project and synthetic fixtures."""
import csv
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
import unittest
from zipfile import ZipFile

from servers.catalog import ROOT, read_tools, validate_case
from servers.storage import Project
from servers.tables import run


class TableWorkers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contracts = read_tools()

    def setUp(self):
        directory = TemporaryDirectory(prefix=".test-")
        self.addCleanup(directory.cleanup)
        self.ctx = Project(directory.name)
        for path in (ROOT / "examples/tables").iterdir():
            if path.suffix in (".csv", ".json", ".xlsx"):
                self.ctx.put(path.suffix[1:], path.read_bytes(), path.stem)
        for key in ("schedule", "boq", "rates"):
            self.ctx.put("csv", (ROOT / "templates" / f"{key}.csv").read_bytes(), key)

    def call(self, name, **args):
        result = run(name, args, self.ctx)
        validate_case({"tool": name, "input": args, "output": result}, self.contracts)
        rows = self.ctx.rows(result["report_id"])
        for row in rows:
            validate_case({"tool": "read_report",
                           "input": {"report_id": result["report_id"], "cursor": None, "limit": 1},
                           "output": dict(rows=[row], next_cursor=None, truncated=False,
                                          report_count=len(rows), stored_count=len(rows))}, self.contracts)
        return result

    def schedule(self, source="schedule", mapping="columns"):
        return self.call("schedule_import", source_id=source, format=self.ctx.kind(source), mapping_id=mapping)

    def cpm(self, schedule, cal="calendar", start="2026-07-27"):
        return self.call("schedule_cpm", schedule_id=schedule["schedule_id"], calendar_id=cal, data_date=start)

    def test_critical_path_and_calendar(self):
        schedule = self.schedule()
        self.assertEqual((schedule["activities"], schedule["warnings"]), (4, 0))
        result = self.cpm(schedule)
        self.assertEqual(result["finish"], "2026-07-30T16:00:00+07:00")
        self.assertEqual(result["critical_count"], 3)
        rows = self.ctx.rows(result["report_id"])
        self.assertEqual([r["subject"] for r in rows if r["rule"] == "critical"], ["A", "B", "D"])
        self.assertIn("float_min=480", next(r["detail"] for r in rows if r["subject"] == "C"))
        day = self.ctx.json("calendar")
        day["holidays"] = ["2026-07-28"]
        cal = self.ctx.put("json", day)
        self.assertEqual(self.cpm(schedule, cal, "2026-07-25")["finish"], "2026-07-31T16:00:00+07:00")

    def test_schedule_logic(self):
        data = self.ctx.read("schedule")
        for wrong in (data.replace(b"A,01,480,DAY,,,", b"A,01,480,DAY,D,FS,0"),
                      data.replace(b"DAY,B,FS", b"DAY,X,FS"),
                      data.replace(b"D,03,480,DAY,C", b"D,03,1,DAY,C"),
                      data.replace(b"A,01", b"=A,01"), data.replace(b"wbs_id", b"activity_id")):
            with self.assertRaises(ValueError):
                self.cpm(self.schedule(self.ctx.put("csv", wrong)))
        for wrong in (data.replace(b"FS", b"SS"), data.replace(b"B,02,960,DAY", b"B,02,960,NIGHT")):
            schedule = self.schedule(self.ctx.put("csv", wrong))
            self.assertGreater(schedule["warnings"], 0)
            with self.assertRaises(ValueError):
                self.cpm(schedule)
        lag = self.schedule(self.ctx.put("csv", data.replace(b"B,FS,0", b"B,FS,30")))
        self.assertEqual(self.cpm(lag)["finish"], "2026-07-31T08:30:00+07:00")
        mapping = self.ctx.put("json", {"columns": {"activity_id": "Task"}})
        renamed = self.ctx.put("csv", data.replace(b"activity_id", b"Task"))
        self.assertEqual(self.schedule(renamed, mapping)["activities"], 4)

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("defusedxml"), "Requires openpyxl defusedxml")
    def test_xlsx_and_rejections(self):
        from openpyxl import Workbook
        wb = Workbook()
        for row in csv.reader(StringIO(self.ctx.read("schedule").decode())):
            wb.active.append(row)

        def xlsx():
            buf = BytesIO()
            wb.save(buf)
            return self.ctx.put("xlsx", buf.getvalue())

        wb.active["C2"] = 480
        self.assertEqual(self.cpm(self.schedule(xlsx()))["critical_count"], 3)
        wb.active["C2"] = "=1+1"
        with self.assertRaises(ValueError):
            self.schedule(xlsx())
        wb.active["C2"] = 480
        wb.active.row_dimensions[2].hidden = True
        with self.assertRaises(ValueError):
            self.schedule(xlsx())
        wb.active.row_dimensions[2].hidden = False
        wb.create_sheet("extra")
        with self.assertRaises(ValueError):
            self.schedule(xlsx())
        for part, content in (("xl/vbaProject.bin", b"x"), ("../x.xml", b"<x/>"),
                              ("xl/workbook.xml", b"<!DOCTYPE x><x/>")):
            buf = BytesIO()
            with ZipFile(buf, "w") as archive:
                archive.writestr(part, content)
            with self.assertRaises(ValueError):
                self.schedule(self.ctx.put("xlsx", buf.getvalue()))

    def test_every_declared_format_at_the_worker_boundary(self):
        from examples.workbench.advisory import batch_case
        from servers import advisory, native
        from servers.review_assets import fingerprint

        def format_values(schema):
            if isinstance(schema, dict):
                yield from schema.get("properties", {}).get("format", {}).get("enum", [])
                for value in schema.values():
                    yield from format_values(value)
            elif isinstance(schema, list):
                for value in schema:
                    yield from format_values(value)

        formats = {name: values for name, tool in self.contracts.items()
                   if (values := list(format_values(tool["inputSchema"])))}
        self.assertEqual(set(formats), {"schedule_import", "cost_report", "docs_propose_batch",
                                        "revit_propose_export", "native_propose"})
        self.assertCountEqual(formats["native_propose"], formats["revit_propose_export"])
        self.assertIn("pre-extracted", self.contracts["qto_extract"]["description"])
        self.assertEqual(set(formats["schedule_import"]), {"csv", "xlsx"})
        self.assertEqual(formats["cost_report"], ["csv"])
        for fmt in formats["schedule_import"]:
            with self.subTest(format=fmt):
                source = "schedule"
                if fmt == "xlsx":
                    if not (find_spec("openpyxl") and find_spec("defusedxml")):
                        self.skipTest("Requires openpyxl and defusedxml")
                    from openpyxl import Workbook
                    book = Workbook()
                    for row in csv.reader(StringIO(self.ctx.read("schedule").decode("utf-8-sig"))):
                        book.active.append(row)
                    buffer = BytesIO()
                    book.save(buffer)
                    source = self.ctx.put("xlsx", buffer.getvalue())
                self.assertEqual(self.schedule(source)["activities"], 4)
        estimate = self.price()
        for fmt in formats["cost_report"]:
            result = self.call("cost_report", estimate_id=estimate["estimate_id"], format=fmt,
                               template_id="cost-columns")
            self.assertEqual(self.ctx.kind(result["artifact_id"]), fmt)
        for fmt in formats["docs_propose_batch"]:
            job = batch_case()
            assets = job["assets"]
            job["args"]["format"] = assets["adv-set"]["format"] = assets["adv-preflight"]["format"] = fmt
            for sheet in assets["adv-set"]["sheets"]:
                sheet["filename"] = sheet["filename"].replace(".pdf", "." + fmt)
            assets["adv-preflight"]["fingerprints"]["set"] = fingerprint(assets["adv-set"])
            local = Project(self.ctx.root / fmt, mode="plan_and_approve")
            for key, payload in assets.items():
                local.put("json", payload, key)
            draft = advisory.evaluate("docs_propose_batch", job["args"], local)
            self.assertFalse(draft["executable"])
        # Exercise only local argument conversion and validation. No host connection.
        for fmt in formats["revit_propose_export"]:
            args = dict(views_id=self.ctx.put("json", {"view_id": 1}), format=fmt,
                        profile_id=self.ctx.put("json", {"profile": "default"}))
            request = native._request(self.ctx, "revit_propose_export", args)
            self.assertEqual(request, native._request(self.ctx, "native_propose", {"change": request}))
            action, fields = native._typed(request, native.CHANGES["revit"])
            self.assertEqual((action, fields["format"]), ("export", fmt))

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("defusedxml"), "Requires openpyxl defusedxml")
    def test_excel_precision_error_identifies_original_cell(self):
        from openpyxl import Workbook
        book = Workbook()
        rows = list(csv.reader(StringIO(self.ctx.read("boq").decode("utf-8-sig"))))
        book.active.append(rows[0])
        book.active.append([])
        book.active.append(rows[1])
        book.active["E3"] = 1.728
        raw, precise = BytesIO(), BytesIO()
        book.save(raw)
        # Preserve the original Excel numeric literal even if the writer limits precision.
        with ZipFile(raw) as source, ZipFile(precise, "w") as target:
            for name in source.namelist():
                data = source.read(name)
                if name == "xl/worksheets/sheet1.xml":
                    data = data.replace(b">1.728<", b">1.7280000000000002<")
                target.writestr(name, data)
        snapshot = self.ctx.put("xlsx", precise.getvalue())
        for operation in (self.extract, self.price):
            with self.assertRaisesRegex(ValueError, "E3 .*dòng 3, cột 5.*quantity.*8 chữ số lẻ"):
                operation(snapshot)
        rates = self.ctx.put("csv", self.ctx.read("rates").replace(b"300000", b"1.7280000000000002"))
        with self.assertRaisesRegex(ValueError, "D2 .*price"):
            self.price(rates=rates)

    def extract(self, snapshot="boq"):
        return self.call("qto_extract", snapshot_id=snapshot, measurement_id="measurement", scope_id="scope")

    def price(self, boq="boq", rates="rates", as_of="2026-07-28"):
        return self.call("cost_estimate", boq_id=boq, rates_id=rates, policy_id="policy",
                         norms_id="norms", currency="VND", as_of=as_of)

    def test_flat_takeoff_to_report(self):
        takeoff = self.extract()
        self.assertEqual((takeoff["measured"], takeoff["unresolved"]), (2, 0))
        boq = self.call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id="mapping")
        self.assertEqual((boq["items"], boq["unmapped"]), (1, 0))
        estimate = self.price(boq["boq_id"])
        self.assertEqual(estimate["total"], "6000000")
        result = self.call("cost_sensitivity", estimate_id=estimate["estimate_id"], material_id="R01", delta_pct=10)
        self.assertEqual(result["delta"], "600000")
        self.assertEqual(self.ctx.json(result["scenario_id"])["total"], "6600000")
        self.assertEqual(self.ctx.json(estimate["estimate_id"])["total"], "6000000")
        exported = self.call("cost_report", estimate_id=estimate["estimate_id"], format="csv",
                             template_id="cost-columns")
        data = self.ctx.read(exported["artifact_id"]).decode("utf-8-sig")
        item, = csv.DictReader(StringIO(data))
        self.assertEqual((item["wbs_id"], item["amount"]), ("02", "6000000"))

    def test_ambiguous_cost_never_returns_a_total(self):
        takeoff = self.extract()
        boq = self.call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id="mapping")["boq_id"]
        self.assertEqual(self.price(boq)["total"], "6000000")
        for price in (b"300.000", b'"300,000"', b"1.234.567", b"300.00", b"300000.00"):
            rates = self.ctx.put("csv", self.ctx.read("rates").replace(b"300000", price))
            with self.assertRaisesRegex(ValueError, "TABLE_NUMBER_INVALID.*D2 .*price"):
                self.price(boq, rates)
        snapshot = self.ctx.put("csv", self.ctx.read("boq").replace(b"12.5", b"1.250"))
        for operation in (self.extract, self.price):
            with self.assertRaisesRegex(ValueError, "E2 .*quantity.*AMBIGUOUS_DECIMAL_SEPARATOR"):
                operation(snapshot)

    def test_factor_error_names_key_and_price_error_is_in_vietnamese(self):
        norms = self.ctx.put("json", dict(factors={"R01": "1.050"}))
        with self.assertRaisesRegex(ValueError, r"factors\.R01.*AMBIGUOUS_DECIMAL_SEPARATOR"):
            self.call("cost_estimate", boq_id="boq", rates_id="rates", policy_id="policy", norms_id=norms,
                      currency="VND", as_of="2026-07-28")
        rates = self.ctx.put("csv", self.ctx.read("rates").replace(b"300000", b"1.234.567"))
        with self.assertRaisesRegex(ValueError, "D2 .*price.*Nhập số không âm") as exc:
            self.price(rates=rates)
        self.assertNotIn("Expected", str(exc.exception))

    def test_edited_estimate_does_not_inherit_the_worker_number_format(self):
        key = self.price()["estimate_id"]
        self.assertTrue(self.ctx.is_normalized(key))
        estimate = self.ctx.json(key)
        estimate["rows"][0].update(quantity="300.000", amount="90000000")
        estimate["total"] = "90000000"
        edited = self.ctx.put("json", estimate)
        self.assertFalse(self.ctx.is_normalized(edited))
        for name, args in (("cost_sensitivity", dict(material_id="R01", delta_pct=10)),
                           ("cost_report", dict(format="csv", template_id="cost-columns"))):
            with self.assertRaisesRegex(ValueError, "dòng 1, cột quantity.*AMBIGUOUS_DECIMAL_SEPARATOR"):
                self.call(name, estimate_id=edited, **args)
        declared = self.ctx.put("json", dict(estimate, number_format=dict(decimal=".", thousands=None)))
        output = self.call("cost_sensitivity", estimate_id=declared, material_id="R01", delta_pct=10)
        self.assertEqual(output["delta"], "9000000")
        estimate["rows"][0].update(quantity="300", price="300.000")
        with self.assertRaisesRegex(ValueError, "dòng 1, cột price.*AMBIGUOUS_DECIMAL_SEPARATOR"):
            self.call("cost_sensitivity", estimate_id=self.ctx.put("json", estimate), material_id="R01", delta_pct=10)

    def test_copied_takeoff_and_boq_cannot_reuse_generated_format(self):
        takeoff = self.extract()
        boq = self.call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id="mapping")
        for kind, result in (("takeoff_id", takeoff), ("boq_id", boq)):
            self.assertTrue(self.ctx.is_normalized(result[kind]))
            document = self.ctx.json(result[kind])
            self.assertNotIn("number_format", document)
            self.assertNotIn("quantity_number_format", document)
            for literal in ("1.250", "300.000", "12.375"):
                document["rows"][0]["quantity"] = literal
                for copy in (document, dict(document, number_format=dict(decimal=".", thousands=None))):
                    with self.subTest(kind=kind, literal=literal, old="number_format" in copy):
                        source = self.ctx.put("json", copy)
                        self.assertFalse(self.ctx.is_normalized(source))
                        error = "dòng 1, cột quantity.*AMBIGUOUS_DECIMAL_SEPARATOR"
                        with self.assertRaisesRegex(ValueError, error) as caught:
                            if kind == "takeoff_id":
                                self.call("qto_map_boq", takeoff_id=source, mapping_id="mapping")
                            else:
                                self.price(source)
                        message = str(caught.exception)
                        self.assertIn("chạy lại từ qto_extract", message)
                        self.assertIn("nhập bằng mã mới", message)
                        if "number_format" in copy:
                            self.assertIn("thay number_format bằng quantity_number_format", message)
                        else:
                            self.assertIn("thêm quantity_number_format", message)
                            self.assertNotIn("thay number_format", message)

    def test_imported_quantity_rejects_leading_zeros_before_reading_separators(self):
        takeoff = self.extract()["takeoff_id"]
        boq = self.call("qto_map_boq", takeoff_id=takeoff, mapping_id="mapping")["boq_id"]
        dot = dict(decimal=".", thousands=None)
        for original in (takeoff, boq):
            document = self.ctx.json(original)
            for literal in ("01.250", "012.500", "0300.000"):
                document["rows"][1]["quantity"] = literal
                for settings in ({}, dict(number_format=dot), dict(quantity_number_format=dot)):
                    with self.subTest(artifact=document["type"], literal=literal, settings=settings):
                        key = self.ctx.put("json", dict(document, **settings))
                        with self.assertRaisesRegex(ValueError, "LEADING_ZERO_QUANTITY · dòng 2, cột quantity"):
                            if original == takeoff:
                                self.call("qto_map_boq", takeoff_id=key, mapping_id="mapping")
                            else:
                                self.price(key)

    def test_unmarked_legacy_assets_after_reopening_require_a_new_verified_input(self):
        takeoff = self.extract()["takeoff_id"]
        boq = self.call("qto_map_boq", takeoff_id=takeoff, mapping_id="mapping")["boq_id"]
        for original in (takeoff, boq):
            document = self.ctx.json(original)
            document["rows"][0]["quantity"] = "12.375"
            document["number_format"] = dict(decimal=".", thousands=None)
            old = self.ctx.put("json", document)
            self.ctx = Project(self.ctx.root)
            self.assertFalse(self.ctx.is_normalized(old))
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR.*bản trong kho"):
                if original == takeoff:
                    self.call("qto_map_boq", takeoff_id=old, mapping_id="mapping")
                else:
                    self.price(old)
            updated = self.ctx.json(old)
            updated["quantity_number_format"] = updated.pop("number_format")
            new = self.ctx.put("json", updated)
            self.assertNotEqual(old, new)
            self.assertEqual(self.ctx.json(old), document)
            if original == takeoff:
                new = self.call("qto_map_boq", takeoff_id=new, mapping_id="mapping")["boq_id"]
            self.assertEqual(self.price(new)["total"], "5962500")

    def test_imported_takeoff_and_boq_accept_deliberate_formats_and_typed_values(self):
        takeoff = self.extract()["takeoff_id"]
        boq = self.call("qto_map_boq", takeoff_id=takeoff, mapping_id="mapping")["boq_id"]
        vi = dict(decimal=",", thousands=".")
        dot = dict(decimal=".", thousands=None)
        for original in (takeoff, boq):
            document = self.ctx.json(original)
            for settings, first, second, expected in (
                    (dict(quantity_number_format=dot), "300.000", "7.5", "92250000"),
                    (dict(number_format=dot), "1234.560", "0.005", "370369500"),
                    (dict(number_format=dot), "1234.560", "0.250", "370443000"),
                    (dict(number_format=vi), "300.000", "7,5", "90002250000"),
                    (dict(quantity_number_format=vi), "300.000", "7,5", "90002250000"),
                    ({}, 12.125, 7.5, "5887500")):
                document["rows"][0]["quantity"] = first
                document["rows"][1]["quantity"] = second
                key = self.ctx.put("json", dict(document, **settings))
                if original == takeoff:
                    key = self.call("qto_map_boq", takeoff_id=key, mapping_id="mapping")["boq_id"]
                    self.assertTrue(self.ctx.is_normalized(key))
                price = self.price(key)
                self.assertEqual(price["total"], expected)
                self.assertTrue(self.ctx.is_normalized(price["estimate_id"]))
            conflict = self.ctx.put("json", dict(document, number_format=vi, quantity_number_format=dot))
            with self.assertRaisesRegex(ValueError, "CONFLICTING_NUMBER_FORMAT"):
                if original == takeoff:
                    self.call("qto_map_boq", takeoff_id=conflict, mapping_id="mapping")
                else:
                    self.price(conflict)

    def test_declared_rates_and_quantities_are_normalized_exactly_once(self):
        spec = dict(decimal=",", thousands=".")
        snap = self.ctx.put("csv", self.ctx.read("boq").replace(b"12.5", b'"12,125"').replace(b"7.5", b'"7,5"'))
        rates = self.ctx.put("csv", self.ctx.read("rates").replace(b"300000", b"300.000"))
        measurement = self.ctx.put("json", dict(self.ctx.json("measurement"), number_format=spec))
        takeoff = self.call("qto_extract", snapshot_id=snap, measurement_id=measurement, scope_id="scope")
        boq = self.call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id="mapping")["boq_id"]
        for key in (takeoff["takeoff_id"], boq):
            self.assertTrue(self.ctx.is_normalized(key))
            self.assertEqual(self.ctx.json(key)["rows"][0]["quantity"], "12.125")
            copy = self.ctx.put("json", self.ctx.read(key))
            self.assertFalse(self.ctx.is_normalized(copy))
            with self.assertRaisesRegex(ValueError, "AMBIGUOUS_DECIMAL_SEPARATOR"):
                if key == boq:
                    self.price(copy)
                else:
                    self.call("qto_map_boq", takeoff_id=copy, mapping_id="mapping")
        for source in (snap, boq):
            policy = dict(self.ctx.json("policy"), rates_number_format=spec, round_places=3)
            if source == snap:
                policy["boq_number_format"] = spec
            result = self.call("cost_estimate", boq_id=source, rates_id=rates, policy_id=self.ctx.put("json", policy),
                               norms_id="norms", currency="VND", as_of="2026-07-28")
            self.assertEqual(result["total"], "5887500.000")
            scenario = self.call("cost_sensitivity", estimate_id=result["estimate_id"], material_id="R01", delta_pct=10)
            self.assertEqual(scenario["delta"], "588750.000")

    @unittest.skipUnless(find_spec("openpyxl") and find_spec("defusedxml"), "Requires openpyxl defusedxml")
    def test_xlsx_typed_quantity_and_price_are_not_text(self):
        from openpyxl import Workbook

        def sheet(source, address, value):
            book = Workbook()
            for row in csv.reader(StringIO(self.ctx.read(source).decode("utf-8-sig"))):
                book.active.append(row)
            book.active[address] = value
            buf = BytesIO()
            book.save(buf)
            book.close()
            return self.ctx.put("xlsx", buf.getvalue())

        snap = sheet("boq", "E2", 12.125)
        rates = sheet("rates", "D2", 300.125)
        self.assertEqual(self.price(snap)["total"], "5887500")
        with self.assertRaisesRegex(ValueError, "D2 .*FRACTIONAL_INTEGER"):
            self.price(snap, rates)
        policy = dict(self.ctx.json("policy"), rates_number_format=dict(decimal=",", thousands="."))
        priced = self.call("cost_estimate", boq_id=snap, rates_id=rates, policy_id=self.ctx.put("json", policy),
                           norms_id="norms", currency="VND", as_of="2026-07-28")
        self.assertEqual(priced["total"], "5890")
        with self.assertRaisesRegex(ValueError, "D2 .*AMBIGUOUS_DECIMAL_SEPARATOR"):
            self.price(snap, sheet("rates", "D2", "300.125"))

    def test_missing_measurement_or_conflicting_mapping_blocks_total(self):
        snapshot = self.ctx.put("csv", self.ctx.read("boq").replace(b"12.5,m2", b"12.5,m3"))
        takeoff = self.extract(snapshot)
        self.assertEqual(takeoff["unresolved"], 1)
        for mapping, count in (("mapping", 1), (self.ctx.put("csv", self.ctx.read("mapping").rstrip()
                                                 + b"\nNetSideArea,m2,WALL02,03,R02\n"), 2)):
            boq = self.call("qto_map_boq", takeoff_id=takeoff["takeoff_id"], mapping_id=mapping)
            self.assertEqual(boq["unmapped"], count)
            self.assertIsNone(self.price(boq["boq_id"])["total"])

    def test_unpriced_or_unsafe_data(self):
        data = self.ctx.read("rates").rstrip()
        later = self.ctx.put("csv", data + b"\nR01,m2,VND,400000,DEMO,2026-08-01\n")
        self.assertEqual(self.price(rates=later)["total"], "6000000")
        self.assertEqual(self.price(rates=later, as_of="2026-08-01")["total"], "8000000")
        for missing in (data.replace(b"m2", b"m3"), data.replace(b"DEMO", b"LATER"),
                        data.replace(b"VND", b"USD"), data + b"\n" + data.splitlines()[-1]):
            result = self.price(rates=self.ctx.put("csv", missing))
            self.assertIsNone(result["total"])
            self.assertEqual(result["unpriced"], 1)
            with self.assertRaises(ValueError):
                self.call("cost_report", estimate_id=result["estimate_id"], format="csv", template_id="cost-columns")
        for invalid in (b"NaN", b"1e999", b"1.0000000000", b"=SUM(A1)", b" @field"):
            with self.assertRaises(ValueError):
                self.price(rates=self.ctx.put("csv", data.replace(b"300000", invalid)))

    def test_sheet_register_and_preflight(self):
        register = self.call("docs_build_register", manifest_id="sheets", template_id="columns")
        self.assertEqual((register["sheets"], register["duplicates"]), (3, 1))
        self.assertEqual(self.ctx.rows(register["report_id"])[0]["rule"], "revision_conflict")
        result = self.call("docs_preflight", manifest_id="sheets", checklist_id="checklist")
        self.assertEqual((result["blockers"], result["warnings"], result["skipped"]), (2, 1, 1))

    def test_offline_delivery(self):
        result = self.call("cde_check_delivery", manifest_id="delivery", bep_id="bep", matrix_id="matrix")
        self.assertEqual((result["violations"], result["unassigned"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
