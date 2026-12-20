"""Create the 4D/5D review workbook for the checked public example."""
from datetime import date, datetime
import json
from pathlib import Path

from examples.lots.bbs_workbook import _bytes
from examples.trades.export_xlsx import _number, _sheet


_SOURCES = ("model", "schedule", "boq", "mapping")
_STAGES = ("before", "after")
_UNITS = {"m3": "m³", "m2": "m²", "m": "m", "ea": "cái"}
_STATUS = {"not_started": "Chưa bắt đầu", "in_progress": "Đang làm", "completed": "Đã xong"}
_DISPOSITION = {"added": "Thêm", "removed": "Bỏ", "quantity": "Lượng", "rate": "Giá"}
_SIGNED = "+#,##0;-#,##0;0"


def _checked_example(review):
    from servers.link_review import evaluate

    directory = Path(__file__).resolve().parent
    sources = {key: json.loads((directory / f"{key}.json").read_text(encoding="utf-8"))
               for key in _SOURCES}
    checked = evaluate(sources)
    if not checked["complete"] or (checked["project"], checked["scope"]) != ("DEMO-VN", "T02"):
        raise ValueError("EXPECTED_CHECKED_PUBLIC_LINK_REVIEW")
    if review != checked:
        raise ValueError("EXPECTED_CHECKED_PUBLIC_LINK_REVIEW")
    return checked


def _summary(book, source, review):
    from openpyxl.styles import Border, Font, PatternFill, Side

    a, b = (review[stage] for stage in _STAGES)
    effects = review["changes"]["effects"]
    rows = [
        ("Tổng tiền (VND)", int(a["total_vnd"]), int(b["total_vnd"]), int(review["delta_vnd"]),
         "Khớp báo cáo QS ở cả hai bản."),
        ("Do đổi khối lượng (VND)", None, None, int(effects["quantity_vnd"]),
         "Định giá lượng B theo giá A."),
        ("Do đổi đơn giá (VND)", None, None, int(effects["rate_vnd"]),
         "Phần còn lại sau tác động khối lượng."),
        ("Do thêm hoặc bỏ mã (VND)", None, None, int(effects["scope_vnd"]),
         "Mã mới trừ mã đã bỏ."),
        ("Ngày chốt chung", date.fromisoformat(a["forecast"]["data_date"]),
         date.fromisoformat(b["forecast"]["data_date"]), None, "Đối chiếu trên cả bốn nguồn."),
        ("Kết thúc dự báo", date.fromisoformat(a["forecast"]["forecast_finish"]),
         date.fromisoformat(b["forecast"]["forecast_finish"]),
         review["changes"]["finish_shift_calendar_days"], "Chênh dự báo B − A theo ngày lịch."),
        ("Trễ mốc kết thúc (ngày LV)", a["forecast"]["finish_variance_days"],
         b["forecast"]["finish_variance_days"], None, "So với mốc gốc theo ngày làm việc."),
        ("Công việc trễ (số việc)", a["forecast"]["late_count"], b["forecast"]["late_count"], None,
         "Khớp ngày dự báo với báo cáo Planning."),
    ]
    for key, label in zip(_SOURCES, ("Đo bóc", "Lịch", "Dự toán", "Phân bổ"), strict=True):
        first, last = (block["sources"][key] for block in (a, b))
        rows.append((label, f"{first['source']} / {first['revision']}",
                     f"{last['source']} / {last['revision']}", None, f"{key}.json"))
    p, q = a["prices"], b["prices"]
    rows.extend([
        ("Nguồn / lần sửa giá", f"{p['price_source']} / {p['price_revision']}",
         f"{q['price_source']} / {q['price_revision']}", None, "Bảng giá giả định."),
        ("Vùng giá / tiền tệ", f"{p['region']} / {p['currency']}",
         f"{q['region']} / {q['currency']}", None, None),
        ("Ngày bảng giá", date.fromisoformat(p["price_date"]), date.fromisoformat(q["price_date"]),
         None, None),
        ("Giá hiệu lực đến", date.fromisoformat(p["valid_until"]),
         date.fromisoformat(q["valid_until"]), None, "Ngày chốt nằm trong kỳ hiệu lực mẫu."),
    ])
    _sheet(book, "Tổng hợp", "Phiếu rà soát liên kết 4D/5D", source,
           "Planning kiểm ngày chốt, lịch và dự báo. QS kiểm đơn vị, nguồn giá và phạm vi thay đổi. "
           "Giá trị 5D là tiền theo khối lượng phân bổ.",
           [("Chỉ tiêu", 33), ("Bản A", 22), ("Bản B", 22),
            ("Chênh B − A", 17), ("Căn cứ kiểm", 49)], rows)
    sheet = book["Tổng hợp"]
    sheet.auto_filter.ref = None
    # Keep the header frozen. Clearing only the pane would leave an orphan bottomLeft selection.
    _formats(sheet, {"E": _SIGNED})
    for cell in sheet[9][1:]:
        cell.fill = PatternFill("solid", fgColor="D9EFEB")
        cell.font = Font(name="Helvetica Neue", size=10, color="104841", bold=True)
    for index in (13, 17, 21):
        for cell in sheet[index][1:]:
            cell.border = Border(top=Side(style="thin", color="87BFB9"))
    for index in range(9, sheet.max_row + 1):
        sheet.row_dimensions[index].height -= 3


def _planning(book, source, review):
    rows = []
    shifts = {row["activity_id"]: row["shift_calendar_days"] for row in review["changes"]["activities"]}
    for stage in _STAGES:
        block = review[stage]
        forecast = block["forecast"]
        for row in forecast["activities"]:
            rows.append((
                forecast["revision"], row["activity_id"], row["wbs_id"], _STATUS[row["status"]],
                date.fromisoformat(row["baseline_start"]), date.fromisoformat(row["baseline_finish"]),
                date.fromisoformat(row["forecast_start"]), date.fromisoformat(row["forecast_finish"]),
                row["remaining_days"], row["finish_variance_days"],
                shifts[row["activity_id"]] if stage == "after" else None,
                ", ".join(row["critical_predecessors"]) or None,
            ))
    schedule = review["before"]
    forecast = schedule["forecast"]
    _sheet(book, "Tiến độ", "Đối chiếu kế hoạch và dự báo", source,
           f"Mốc gốc {forecast['baseline_id']}. Lịch {schedule['calendar_id']} theo múi giờ "
           f"{schedule['timezone']}. Trễ so mốc gốc tính theo ngày làm việc (LV). "
           "Chênh kết thúc B − A tính theo ngày lịch.",
           [("Bản", 7), ("Mã việc", 9), ("WBS", 9), ("Trạng thái", 17),
            ("Bắt đầu gốc", 12), ("Kết thúc gốc", 12),
            ("Dự báo bắt đầu", 12), ("Dự báo kết thúc", 12),
            ("Còn lại (ngày LV)", 11), ("Trễ KT (ngày LV)", 10),
            ("Chênh KT (ngày lịch)", 11), ("Tiền nhiệm găng", 12)], rows)
    _formats(book["Tiến độ"], {"K": _SIGNED, "L": _SIGNED})


def _costs(book, source, review):
    rows = []
    for row in review["changes"]["items"]:
        a, b = (row[stage] or {} for stage in _STAGES)
        rows.append((
            row["item_code"], _UNITS[(b or a)["unit"]],
            ", ".join(_DISPOSITION[x] for x in row["changes"]) or "Giữ nguyên",
            _number(a.get("quantity")), _number(b.get("quantity")),
            _number(a.get("unit_price_vnd")), _number(b.get("unit_price_vnd")),
            _number(a.get("amount_vnd")), _number(b.get("amount_vnd")),
            int(row["quantity_vnd"]), int(row["rate_vnd"]), int(row["scope_vnd"]), int(row["delta_vnd"]),
        ))
    _sheet(book, "So sánh BOQ", "Chênh lệch chi phí theo mã BOQ", source,
           "Tiền và đơn giá theo VND. Ô trống là mã vắng ở lần sửa đó. Mã giữ lại lấy lượng B × giá A "
           "làm mốc tách ảnh hưởng của lượng và giá, làm tròn đến đồng theo mã BOQ.",
           [("Mã BOQ", 10), ("ĐVT", 7), ("Thay đổi", 11), ("Lượng A", 9), ("Lượng B", 9),
            ("Giá A", 12), ("Giá B", 12), ("Tiền A", 13), ("Tiền B", 13),
            ("Do lượng", 12), ("Do giá", 12), ("Do phạm vi", 12), ("Chênh B − A", 13)], rows)
    _formats(book["So sánh BOQ"], {**dict.fromkeys("EF", "#,##0.0"),
                                  **dict.fromkeys("GHIJ", "#,##0"),
                                  **dict.fromkeys("KLMN", _SIGNED)})


def _links(book, source, review):
    rows = []
    for stage in _STAGES:
        block = review[stage]
        for line in block["lines"]:
            rows.append((
                block["sources"]["mapping"]["revision"], line["measure_id"], line["element_id"],
                line["basis"], line["rule"], line["activity_id"], line["wbs_id"], line["item_code"],
                _UNITS[line["unit"]], _number(line["weight"]), _number(line["quantity"]),
                int(line["unit_price_vnd"]), int(line["amount_vnd"]),
            ))
    _sheet(book, "Dòng liên kết", "Đối chiếu cấu kiện, WBS và BOQ", source,
           "Mỗi dòng là một phân bổ của mã đo. Tỷ trọng nhân lượng nguồn ra lượng phân bổ. "
           "Tổng hợp trong từng bản và theo từng đơn vị. Giá và tiền theo VND.",
           [("Bản", 7), ("Mã đo", 9), ("Mã cấu kiện", 13), ("Cơ sở đo", 15), ("Quy tắc đo", 15),
            ("Mã việc", 9), ("WBS", 9), ("Mã BOQ", 10), ("ĐVT", 7), ("Tỷ trọng", 10),
            ("Lượng phân bổ", 13), ("Đơn giá", 12), ("Thành tiền", 14)], rows)
    _formats(book["Dòng liên kết"], {"K": "0%", "L": "#,##0.00"})


def _formats(sheet, columns):
    for column, number_format in columns.items():
        for cell in sheet[column][8:]:
            cell.number_format = number_format


def build(review: dict) -> bytes:
    """Return a reproducible, formula-free XLSX of the checked public review."""
    checked = _checked_example(review)

    from openpyxl import Workbook

    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.title = "Phiếu rà soát liên kết 4D/5D"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    a, b = (checked[stage]["forecast"] for stage in _STAGES)
    day_a, day_b = (date.fromisoformat(row["data_date"]).strftime("%d/%m/%Y") for row in (a, b))
    source = (f"{checked['project']} / {checked['scope']}. A chốt {day_a}, B chốt {day_b}. "
              "Dữ liệu giả định. Phiếu rà soát, chưa phê duyệt.")
    for render in (_summary, _planning, _costs, _links):
        render(book, source, checked)
    for sheet in book:
        if sheet.auto_filter.ref:
            sheet.freeze_panes = "D9"
        sheet.print_area = f"A1:{sheet.cell(sheet.max_row, sheet.max_column).coordinate}"
        sheet.print_options.horizontalCentered = True
        sheet.page_setup.fitToHeight = 1
        sheet.page_margins.left = sheet.page_margins.right = 0.3
        sheet.page_margins.top = sheet.page_margins.bottom = 0.35
    return _bytes(book)
