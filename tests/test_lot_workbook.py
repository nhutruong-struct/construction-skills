from copy import deepcopy
from importlib.util import find_spec
from io import BytesIO
import unittest
from zipfile import ZipFile

from examples.lots.workbook import build


def sample():
    records = [dict(discipline=d, source=f"DEMO-{d}", revision=f"0{i}",
                    scope="LOT-A", data_date="2026-08-04")
               for i, d in enumerate(("qs", "qa", "planning", "prices"), 1)]
    quantities = [dict(wall_id="0001", net_m2="10", net_m3="2", unlocated_count=0),
                  dict(wall_id="0002", net_m2="3", net_m3="0.6", unlocated_count=1)]
    schedule = dict(complete=False, late_activities=["0012"], lines=[
        dict(wall_id="0002", activity_id="", wbs_id="", forecast_finish="",
             finish_variance_days=None, status="unmapped"),
        dict(wall_id="0001", activity_id="0012", wbs_id="01.02", forecast_finish="2026-08-06",
             finish_variance_days=2, status="mapped")])
    cost = dict(complete=False, subtotal_vnd="2000000", total_vnd=None, lines=[
        dict(wall_id="0002", item_code="", unit="", quantity="", unit_price_vnd="", amount_vnd="",
             status="unmapped"),
        dict(wall_id="0001", item_code="0099", unit="m3", quantity="2", unit_price_vnd="1000000",
             amount_vnd="2000000", status="priced")])
    actions = [dict(code="BOQ", subject="0002", owner="QS", action="Điền mã BOQ"),
               dict(code="WBS", subject="0002", owner="KH", action="Kiểm tra WBS")]
    return dict(source="DEMO", revision="R02", scope="LOT-A", data_date="2026-08-04",
                records=records, baseline_id="0007", request_id="0044", qa_status="ready_for_review",
                status="needs_action", approved=False, write_allowed=False, quantities=quantities,
                schedule=schedule, cost=cost, actions=actions)


def reopen(result):
    from openpyxl import load_workbook

    return load_workbook(BytesIO(build(result)), data_only=False)


@unittest.skipUnless(find_spec("openpyxl"), "Install the Phase 1 extra for XLSX tests")
class LotWorkbook(unittest.TestCase):
    def test_three_reproducible_filterable_drafts(self):
        data = sample()
        before = deepcopy(data)
        blob = build(data)
        self.assertEqual(data, before)
        self.assertEqual(blob, build(before))
        book = reopen(data)
        self.assertEqual(book.sheetnames, ["Đối chiếu 4D 5D", "Việc cần xử lý", "Nguồn hồ sơ"])
        for sheet in book:
            self.assertIn("bản nháp mẫu", sheet["B2"].value)
            for key in ("source", "revision", "scope", "data_date"):
                self.assertIn(data[key], sheet["B5"].value)
            self.assertIn("Dữ liệu minh họa", sheet["B6"].value)
            self.assertIn("thanh toán", sheet["B6"].value)
            self.assertEqual(sheet.auto_filter.ref, "B8:" + sheet.cell(
                sheet.max_row, sheet.max_column).coordinate)
            self.assertEqual(sheet.freeze_panes, "C9" if sheet == book.active else "A9")

    def test_match_by_wall_not_row_and_preserve_codes(self):
        sheet = reopen(sample()).active
        for column, code in (("B", "0001"), ("F", "0012"), ("G", "01.02"), ("J", "0099")):
            self.assertEqual(sheet[column + "9"].value, code)
            self.assertEqual(sheet[column + "9"].data_type, "s")
        self.assertEqual(sheet["H9"].value.date().isoformat(), "2026-08-06")
        self.assertEqual(sheet["I9"].value, 2)
        self.assertEqual(sheet["K9"].value, "m³")
        self.assertEqual(sheet["L9"].value, 2)
        self.assertEqual(sheet["N9"].value, 2000000)
        self.assertEqual(sheet["N9"].number_format, "#,##0")
        self.assertEqual(sheet["E10"].value, 1)
        self.assertIn("2.000.000 VND", sheet["B6"].value)
        self.assertIn("Chưa đủ", sheet["B6"].value)
        for column in "GHIJKLMN":
            self.assertIsNone(sheet[column + "10"].value)

    def test_large_amounts_and_fine_quantities_keep_precision(self):
        data = sample()
        quantity, price, amount = "123456.123456789012", "999999999999999999", "123456123456789011876544"
        data["quantities"][0]["net_m3"] = quantity
        data["cost"]["lines"][1].update(quantity=quantity, unit_price_vnd=price, amount_vnd=amount)
        data["cost"]["subtotal_vnd"] = amount
        data["quantities"][1]["net_m3"] = "0.000000000001"
        sheet = reopen(data).active
        for col, expected in (("D", quantity), ("L", quantity), ("M", price), ("N", amount)):
            self.assertEqual(sheet[col + "9"].value, expected)
        self.assertEqual(sheet["D10"].value, 1e-12)
        self.assertEqual(sheet["D10"].number_format, "#,##0.00##########")

    def test_empty_actions_keep_a_filterable_header_and_no_fake_entry(self):
        data = sample()
        data["quantities"] = data["quantities"][:1]
        data["schedule"].update(complete=True, lines=data["schedule"]["lines"][1:])
        data["cost"].update(complete=True, total_vnd="2000000", lines=data["cost"]["lines"][1:])
        data.update(status="ready_for_review", actions=[])
        book = reopen(data)
        self.assertIn("Tổng tạm tính 2.000.000 VND", book.active["B6"].value)
        actions = book["Việc cần xử lý"]
        self.assertEqual(actions.max_row, 8)
        self.assertIn("Vẫn cần người kiểm", actions["B6"].value)
        self.assertEqual(actions.auto_filter.ref, "B8:E8")

    def test_actions_grouped_by_owner_and_records_keep_independent_revisions(self):
        book = reopen(sample())
        actions = book["Việc cần xử lý"]
        self.assertEqual([actions[f"B{i}"].value for i in (9, 10)], ["KH", "QS"])
        records = book["Nguồn hồ sơ"]
        self.assertEqual(records["G10"].value, "0044")
        self.assertEqual(records["G11"].value, "0007")
        for idx, row in enumerate(sample()["records"], 9):
            self.assertEqual(records[f"C{idx}"].value, row["source"])
            self.assertEqual(records[f"D{idx}"].value, row["revision"])
            self.assertEqual(records[f"F{idx}"].value.date().isoformat(), row["data_date"])

    def test_text_stays_inert_and_no_external_relationships(self):
        data = sample()
        value = '=HYPERLINK("https://example.invalid","click")'
        data["actions"][0].update(subject="#REF!", action=value)
        data["records"][0].update(source=value)
        data["cost"]["lines"][1].update(item_code=value)
        book = reopen(data)
        for cell in (book.active["J9"], book["Việc cần xử lý"]["E10"], book["Nguồn hồ sơ"]["C9"]):
            self.assertEqual(cell.value, value)
            self.assertIsNone(cell.hyperlink)
        for sheet in book:
            for row in sheet:
                self.assertFalse(any(cell.data_type in {"e", "f"} for cell in row))
        with ZipFile(BytesIO(build(data))) as archive:
            for path in archive.namelist():
                if path.endswith(".rels"):
                    self.assertNotIn(b'TargetMode="External"', archive.read(path))

    def test_duplicate_missing_and_unexpected_wall_rows_fail(self):
        for group in ("schedule", "cost"):
            data = sample()
            rows = data[group]["lines"]
            rows.append(rows[0])
            with self.assertRaisesRegex(ValueError, "DUPLICATE_WALL"):
                build(data)
            rows.pop()
            rows[0] = {**rows[0], "wall_id": "OTHER"}
            with self.assertRaisesRegex(ValueError, "LOT_WALL_MISMATCH"):
                build(data)
            rows.pop(0)
            with self.assertRaisesRegex(ValueError, "LOT_WALL_MISMATCH"):
                build(data)

    def test_approval_or_write_permission_cannot_be_implied(self):
        for key in ("approved", "write_allowed"):
            with self.assertRaisesRegex(ValueError, "EXPECTED_DRAFT_LOT"):
                build({**sample(), key: True})
