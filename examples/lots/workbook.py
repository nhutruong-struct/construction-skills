"""Export a computed wall_lot_review example in memory. No live application access."""
from datetime import date, datetime
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.trades.export_xlsx import _number, _sheet, _source


_WARNING = "Dữ liệu minh họa. Không dùng để nghiệm thu hoặc thanh toán."
_STATUS = {"needs_action": "Cần bổ sung", "ready_for_review": "Chờ người kiểm"}
_COST = {"priced": "Đã tính giá", "unmapped": "Chưa có mã BOQ",
         "missing_price": "Thiếu đơn giá", "unit_mismatch": "Sai đơn vị"}
_DISCIPLINE = {"qs": "Đo bóc", "qa": "QA/QC", "planning": "Tiến độ", "prices": "Đơn giá"}


def _by_wall(lines):
    index = {r["wall_id"]: r for r in lines}
    if len(index) != len(lines):
        raise ValueError("DUPLICATE_WALL")
    return index


def _walls(book, result, source):
    from openpyxl.styles import PatternFill

    cost = result["cost"]
    walls = _by_wall(result["quantities"])
    activities = _by_wall(result["schedule"]["lines"])
    prices = _by_wall(cost["lines"])
    if not walls or walls.keys() != activities.keys() or walls.keys() != prices.keys():
        raise ValueError("LOT_WALL_MISMATCH")

    rows = []
    for wall, q in walls.items():
        task, price = activities[wall], prices[wall]
        finish = task["forecast_finish"]
        rows.append((wall, _number(q["net_m2"]), _number(q["net_m3"]), q["unlocated_count"],
                     task["activity_id"] or "Chưa gắn", task["wbs_id"] or None,
                     date.fromisoformat(finish) if finish else None, task["finish_variance_days"],
                     price["item_code"] or None, {"m2": "m²", "m3": "m³", "": None}[price["unit"]],
                     *(_number(price[k] or None) for k in ("quantity", "unit_price_vnd", "amount_vnd")),
                     _COST[price["status"]]))

    amount = f"{int(cost['subtotal_vnd']):,}".replace(",", ".")
    label = "Tổng tạm tính" if cost["complete"] else "Tạm tính riêng các dòng có giá"
    note = f"{label} {amount} VND. "
    if not cost["complete"]:
        note += "Chưa đủ dữ liệu để tính tổng lô. "
    note += "Số ngày lệch dương là trễ so với kế hoạch gốc. " + _WARNING
    _sheet(book, "Đối chiếu 4D 5D", "Khối lượng, tiến độ và chi phí tường", source, note,
           [("Mã tường", 16), ("Diện tích còn lại (m²)", 18), ("Thể tích còn lại (m³)", 19),
            ("Lỗ chưa rõ vị trí", 13), ("Mã công việc", 19), ("Mã WBS", 14),
            ("Dự báo xong", 17), ("Lệch (ngày làm việc)", 15), ("Mã BOQ", 18), ("Đơn vị", 10),
            ("Khối lượng", 19), ("Đơn giá (VND)", 25), ("Tạm tính (VND)", 26), ("Tình trạng giá", 23)],
           rows)
    sheet = book.worksheets[-1]
    sheet.freeze_panes = "C9"
    attention = PatternFill("solid", fgColor="FFE5CD")
    for i, values in enumerate(rows, 9):
        for col in ("C", "D", "L", "M", "N"):
            cell = sheet[f"{col}{i}"]
            if cell.data_type == "n" and cell.value is not None:
                cell.number_format = "#,##0" if col in ("M", "N") else "#,##0.00##########"
        wall = values[0]
        for col, flag in (("E", walls[wall]["unlocated_count"]),
                          ("F", activities[wall]["status"] == "unmapped"),
                          ("I", (activities[wall]["finish_variance_days"] or 0) > 0),
                          ("O", prices[wall]["status"] != "priced")):
            if flag:
                sheet[f"{col}{i}"].fill = attention


def _actions(book, result, source):
    actions = sorted(result["actions"], key=lambda r: r["owner"])
    note = (f"Còn {len(actions)} việc. Lọc theo người phụ trách để bàn giao. " if actions
            else "Không có việc tồn đọng trong bản trích. Vẫn cần người kiểm. ")
    _sheet(book, "Việc cần xử lý", "Bàn giao theo người phụ trách", source, note + _WARNING,
           [("Phụ trách", 23), ("Đối tượng", 24), ("Mã vấn đề", 33), ("Việc cần làm", 72)],
           ((r["owner"], r["subject"], r["code"], r["action"]) for r in actions))


def _records(book, result, source):
    refs = {"qa": result["request_id"], "planning": result["baseline_id"]}
    note = (f"Hồ sơ QA/QC · {_STATUS[result['qa_status']]}. Đối chiếu lần sửa của từng nguồn "
            "với hồ sơ đã bàn giao. " + _WARNING)
    _sheet(book, "Nguồn hồ sơ", "Bốn nguồn dữ liệu của lô", source, note,
           [("Nhóm hồ sơ", 20), ("Mã nguồn", 26), ("Lần sửa", 15), ("Phạm vi", 23),
            ("Ngày chốt", 17), ("Mã yêu cầu hoặc kế hoạch gốc", 30)],
           ((_DISCIPLINE[r["discipline"]], r["source"], r["revision"], r["scope"],
             date.fromisoformat(r["data_date"]), refs.get(r["discipline"])) for r in result["records"]))


def build(result: dict) -> bytes:
    """Render a validated, unapproved example with stable metadata and ZIP timestamps."""
    from openpyxl import Workbook
    from openpyxl.writer.excel import ExcelWriter

    if result["approved"] is not False or result["write_allowed"] is not False:
        raise ValueError("EXPECTED_DRAFT_LOT")
    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    source = (f"Lô {result['scope']} · {_source(result)} · Chốt ngày {result['data_date']} "
              f"· {_STATUS[result['status']]}")
    _walls(book, result, source)
    _actions(book, result, source)
    _records(book, result, source)
    if "revit" in result:
        revit = result["revit"]
        data = _by_wall(revit["measurements"])
        tags = _by_wall(revit["bindings"])
        if set(data) != set(tags) or set(data) != set(revit["checked_ids"]):
            raise ValueError("LOT_REVIT_IDS")
        _sheet(book, "Đọc từ Revit", "Đối chiếu tường đặc với số đo Revit", source,
               "Sai lệch cho phép 0,000001 m² và 0,000001 m³. " + _WARNING,
               [("ID tường", 17), ("Diện tích (m²)", 22), ("Thể tích (m³)", 22),
                ("Lỗ mở", 12), ("WBS và công việc", 28), ("Mã BOQ và đơn vị", 28)],
               ((key, _number(data[key]["area_m2"]), _number(data[key]["volume_m3"]),
                 data[key]["opening_count"], tags[key]["schedule_code"], tags[key]["boq_code"])
                for key in revit["checked_ids"]))

    raw, output = BytesIO(), BytesIO()
    ExcelWriter(book, ZipFile(raw, "w")).save()
    with ZipFile(raw) as archive, ZipFile(output, "w") as target:
        for path in sorted(archive.namelist()):
            info = ZipInfo(path)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, archive.read(path), compress_type=ZIP_DEFLATED)
    return output.getvalue()
