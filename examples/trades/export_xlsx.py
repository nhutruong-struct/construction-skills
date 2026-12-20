"""Build filterable snapshots of the public, fictional trade examples in memory."""
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from textwrap import wrap
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def _source(record):
    return f"{record['source']} (lần sửa {record['revision']})"


def _number(value):
    """Keep numbers beyond Excel's 15 significant digits intact as literal text."""
    if value is None:
        return None
    amount = Decimal(str(value))
    return amount if len(amount.as_tuple().digits) <= 15 else str(value)


def _cell(sheet, row, col, value):
    cell = sheet.cell(row, col, value)
    if isinstance(value, str):
        # openpyxl infers formulas and error codes when assigning untrusted text.
        cell.data_type = "s"
    elif isinstance(value, Decimal):
        cell.number_format = "#,##0.00#######"
    elif isinstance(value, date):
        cell.number_format = "dd/mm/yyyy"
    elif isinstance(value, int):
        cell.number_format = "#,##0"
    return cell


def _sheet(book, name, title, source, note, columns, rows):
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    sheet = book.create_sheet(name)
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.print_title_rows = "1:8"
    sheet.freeze_panes = "A9"
    sheet.column_dimensions["A"].width = 2
    sheet.row_dimensions[1].height = sheet.row_dimensions[4].height = 7
    sheet.row_dimensions[7].height = 6
    end = len(columns) + 1

    def font(color="1A3846", bold=False, size=10):
        return Font(name="Helvetica Neue", size=size, bold=bold, color=color)

    def lines(text, width):
        return sum(max(1, len(wrap(s, max(6, int(width * .82) - 2)))) for s in str(text).split("\n"))

    heading = _cell(sheet, 2, 2, title + " (bản nháp mẫu)")
    heading.font = font("123B51", True, 14)
    heading.alignment = Alignment(vertical="center")
    sheet.row_dimensions[2].height = 30
    for col in range(2, end + 1):
        sheet.cell(2, col).border = Border(bottom=Side(style="thin", color="87BFB9"))
    _cell(sheet, 3, 2, name).font = font("14685F", True)
    for index, text in ((5, source), (6, note)):
        sheet.merge_cells(start_row=index, start_column=2, end_row=index, end_column=end)
        cell = _cell(sheet, index, 2, text)
        cell.font = font("365360" if index == 5 else "794110", index == 6)
        cell.fill = PatternFill("solid", fgColor="EDF5F5" if index == 5 else "FFF3D8")
        cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        sheet.row_dimensions[index].height = 10 + 16 * lines(text, sum(w for _, w in columns))

    sheet.row_dimensions[8].height = 37
    for col, (label, width) in enumerate(columns, 2):
        sheet.column_dimensions[get_column_letter(col)].width = width
        cell = _cell(sheet, 8, col, label)
        cell.font = font("FFFFFF", True)
        cell.fill = PatternFill("solid", fgColor="116963")
        cell.border = Border(right=Side(style="thin", color="FFFFFF"))
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row, values in enumerate(rows, 9):
        height = 1
        for col, (value, (_, width)) in enumerate(zip(values, columns, strict=True), 2):
            cell = _cell(sheet, row, col, value)
            cell.font = font(bold=col == 2)
            if row % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F0F6F8")
            align = "left" if isinstance(value, str) else "right"
            cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=True, indent=1)
            height = max(height, lines(value, width))
        sheet.row_dimensions[row].height = min(409, 9 + 16 * height)
    sheet.auto_filter.ref = f"B8:{get_column_letter(end)}{sheet.max_row}"


def _boq(book, data):
    source = "Kỳ này dùng " + _source(data) + ". "
    previous = data["previous_boq"]
    source += "Kỳ trước dùng " + _source(previous) + "." if previous else "Chưa có kỳ trước."
    statuses = {"both": "Có cả hai kỳ", "previous_only": "Chỉ kỳ trước",
                "current_only": "Chỉ kỳ này", "no_baseline": "Chưa có kỳ trước"}
    note = "Chênh lệch bằng kỳ này trừ kỳ trước. " if previous else "Để trống phần so sánh. "
    note += f"Có {len(data['unmapped'])} dòng tường chưa gán mã, chưa cộng vào BOQ."
    _sheet(book, "Đối chiếu BOQ", "Khối lượng xây tường", source, note,
           [("Mã BOQ", 22), ("Đơn vị", 12), ("Kỳ này", 18), ("Kỳ trước", 18),
            ("Chênh lệch", 18), ("Phạm vi so sánh", 25)],
           ((r["item_code"], {"m2": "m²", "m3": "m³"}[r["unit"]], _number(r["current"]),
             _number(r["previous"]), _number(r["delta"]), statuses[r["status"]])
            for r in data["totals"]))
    rule = data["deduction"]
    mode = rule["mode"]
    deduction = {"all": "Trừ mọi lỗ mở.", "none": "Không trừ lỗ mở.",
                 "above": f"Trừ từng lỗ lớn hơn {rule['threshold_m2']} m².",
                 "at_least": f"Trừ từng lỗ từ {rule['threshold_m2']} m² trở lên."}[mode]
    _sheet(book, "Chi tiết tường", "Đo bóc theo mã tường", source,
           deduction + " Kiểm tra vị trí lỗ còn thiếu trước khi chốt khối lượng.",
           [("Mã tường", 17), ("Số lượng", 12), ("Diện tích thô (m²)", 16),
            ("Lỗ mở (m²)", 15), ("Khấu trừ (m²)", 15), ("Còn lại (m²)", 15),
            ("Thể tích còn lại (m³)", 17), ("Mã BOQ", 18), ("Lỗ thiếu vị trí", 22)],
           ((r["wall_id"], r["count"], *(_number(r[key]) for key in
             ("gross_m2", "openings_m2", "deducted_m2", "net_m2", "net_m3")),
             r["boq"]["item_code"] if r["boq"] else "Chưa gán",
             ", ".join(r["unlocated_ids"])) for r in data["lines"]))


def _revit(book, data):
    source = "Bản trích Revit " + _source(data) + ". Chưa ghi vào mô hình."
    note = (f"Tạm dừng. Cần làm rõ {len(data['stops'])} vấn đề trong bảng Điểm dừng."
            if data["stops"] else "Chuyển đề xuất cho người kiểm trước khi thay đổi mô hình.")
    actions = {"create": "Tạo mới", "update": "Cập nhật", "existing": "Tờ hiện có"}
    changes = data["changes"]
    if changes:
        positions = []
        params = []
        for change in changes:
            key = change["id"]
            for phase, point in (("Hiện có", change["before"]), ("Đề xuất", change["after"])):
                if point is not None:
                    positions.append((key, actions[change["action"]], phase,
                                      point["type_id"], point["level_id"], point["host_id"],
                                      *(point["point_mm"][axis] for axis in "xyz"),
                                      change["family"] if phase == "Đề xuất" else None,
                                      change["type_name"] if phase == "Đề xuất" else None))
            for p in change["parameters"]:
                params.append((key, p["target_id"], p["binding"], p["key"], p["before"], p["after"]))
        _sheet(book, "Phần tử", "Vị trí và loại phần tử Revit", source, note,
               [("Mã phần tử", 18), ("Thao tác", 16), ("Trạng thái", 16), ("Mã Type", 18),
                ("Mã tầng", 14), ("Mã host", 16), ("X (mm)", 14), ("Y (mm)", 14), ("Z (mm)", 14),
                ("Family đề xuất", 22), ("Tên Type đề xuất", 19)],
               positions)
        if params:
            _sheet(book, "Tham số", "Thay đổi tham số Revit", source,
                   "Kiểm tra phạm vi ảnh hưởng của các phần tử dùng chung Type.",
                   [("Mã phần tử", 19), ("Mã đích", 19), ("Phạm vi", 16), ("Tham số", 24),
                    ("Hiện có", 24), ("Đề xuất", 24)], params)
    if data["sheets"]:
        _sheet(book, "Bố trí tờ", "Khung hình đề xuất trên giấy", source, note,
               [("Số tờ", 16), ("Thao tác", 16), ("Tên tờ", 25), ("Mã view", 16),
                ("Tên view", 23), ("Tỷ lệ 1/n", 13), ("Tâm X (mm)", 15), ("Tâm Y (mm)", 15),
                ("Rộng (mm)", 14), ("Cao (mm)", 14)],
               ((s["number"], actions[s["action"]], s["title"],
                 *(v.get(k) for k in ("view_id", "name", "scale", "x_mm", "y_mm", "width_mm", "height_mm")))
                for s in data["sheets"] for v in s["proposed"] or [{}]))
    if data["stops"]:
        _sheet(book, "Điểm dừng", "Vấn đề cần làm rõ", source, note,
               [("Đối tượng", 22), ("Mã vấn đề", 31), ("Nội dung cần kiểm tra", 63)],
               ((r["target"], r["code"], r["detail"]) for r in data["stops"]))
    _sheet(book, "Kiểm tra lại", "Đối chiếu sau thao tác Revit", source,
           "Chỉ dùng danh sách này sau khi có quyền thực hiện và biên nhận thao tác.",
           [("Thứ tự", 14), ("Nội dung cần đối chiếu", 86)], enumerate(data["post_checks"], 1))


def _quality(book, data):
    draft = data["draft"]
    source = f"Lô {data['scope']} theo {_source(data)}. Người kiểm {draft['reviewer']}."
    observations = {"measured": "Đã đo", "conforms": "Phù hợp", "deviation": "Sai lệch",
                    "pending": "Đang chờ"}
    rows = []
    for check in draft["checks"]:
        rule = check["rule"]
        result = check["result"] or {}
        rows.append((rule["id"], rule["criterion"], rule["minimum"], rule["maximum"], rule["unit"],
                     result.get("value"), result.get("unit"), observations.get(result.get("observation")),
                     "Có" if rule["hold_point"] else "Không", rule["document"],
                     "Khớp hồ sơ" if check["status"] == "consistent" else "Chờ xử lý"))
    _sheet(book, "Kiểm tra ITP", "Hồ sơ nghiệm thu theo lô", source, draft["condition"],
           [("Mục ITP", 14), ("Tiêu chí", 30), ("Cận dưới", 12), ("Cận trên", 12),
            ("Đơn vị ITP", 12), ("Số đo", 12), ("Đơn vị đo", 12), ("Ghi nhận", 16),
            ("Điểm dừng", 13), ("Chứng từ yêu cầu", 17), ("Đối chiếu", 17)], rows)
    if data["findings"]:
        _sheet(book, "Việc cần xử lý", "Bổ sung hồ sơ nghiệm thu", source, draft["condition"],
               [("Đối tượng", 20), ("Phụ trách", 20), ("Mã vấn đề", 31), ("Việc cần làm", 63)],
               ((r["subject"], r["owner"], r["code"], r["action"]) for r in data["findings"]))


def _planning(book, data):
    source = (f"{_source(data)} chốt cuối ngày {data['data_date']}. "
              f"Kế hoạch gốc {data['baseline_id']} kết thúc ngày {data['baseline_finish']}.")
    note = (f"Dự báo kết thúc ngày {data['forecast_finish']}, lệch {data['finish_variance_days']:+d} "
            f"ngày làm việc. Có {data['late_count']} việc trễ mốc kết thúc. Số dương là trễ.")
    states = {"completed": "Hoàn thành", "in_progress": "Đang làm", "not_started": "Chưa làm"}
    _sheet(book, "Tiến độ", "So sánh với kế hoạch gốc", source, note,
           [("Mã việc", 16), ("Mã WBS", 14), ("Tình trạng", 17), ("Còn lại (ngày)", 14),
            ("Bắt đầu gốc", 16), ("Kết thúc gốc", 16), ("Bắt đầu cập nhật", 16),
            ("Kết thúc cập nhật", 16), ("Lệch kết thúc (ngày)", 17), ("Dự trữ (ngày)", 15),
            ("Việc găng liền trước", 21)],
           ((r["activity_id"], r["wbs_id"], states[r["status"]], r["remaining_days"],
             *(date.fromisoformat(r[k]) for k in ("baseline_start", "baseline_finish",
                                                   "forecast_start", "forecast_finish")),
             r["finish_variance_days"], r["float_days"], ", ".join(r["critical_predecessors"]))
            for r in data["activities"]))
    if data["lookahead"]:
        signals = {"pushed_out": "Chuyển kỳ sau", "finish_late": "Trễ kết thúc",
                   "start_late": "Trễ bắt đầu", "critical": "Việc găng", "on_track": "Theo kế hoạch"}
        _sheet(book, "Kế hoạch ngắn hạn", "Rà soát việc sắp tới", source,
               f"Kỳ từ {data['window_start']} đến {data['window_end']}. Đối chiếu ngày bàn giao với tổ phụ trách.",
               [("Mã việc", 18), ("Dự báo", 22), ("Việc phải chờ", 24), ("Đề xuất xử lý", 72)],
               ((r["activity_id"], signals[r["signal"]], ", ".join(b["activity_id"] for b in r["blockers"]),
                 r["recommendation"]) for r in data["lookahead"]))


def build(case: dict) -> bytes:
    """Export one validated case.json snapshot. No formulas, network or workspace writes."""
    from openpyxl import Workbook
    from openpyxl.writer.excel import ExcelWriter

    exporters = {"qs_wall_boq": _boq, "revit_model_package": _revit,
                 "qa_inspection_dossier": _quality, "planning_lookahead": _planning}
    if case["tool"] not in exporters:
        raise ValueError("Không hỗ trợ xuất Excel cho công cụ này.")
    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    exporters[case["tool"]](book, case["output"])
    # Workbook.save() rewrites the modified time. Use the underlying writer with
    # fixed metadata, then strip the ZIP member timestamps for reproducible embeds.
    raw, result = BytesIO(), BytesIO()
    ExcelWriter(book, ZipFile(raw, "w")).save()
    with ZipFile(raw) as source, ZipFile(result, "w") as target:
        for path in sorted(source.namelist()):
            info = ZipInfo(path)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, source.read(path), compress_type=ZIP_DEFLATED)
    return result.getvalue()
