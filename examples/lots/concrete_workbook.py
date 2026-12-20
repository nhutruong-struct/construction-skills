"""Export a revit_concrete_review snapshot in memory, without accessing Revit."""
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, localcontext
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.trades.export_xlsx import _cell, _number, _sheet


_KINDS = {"footing": "Móng", "column": "Cột", "beam": "Dầm", "slab": "Sàn"}
_CHANGES = {"added": "Thêm mới", "removed": "Đã bỏ", "changed": "Thay đổi",
            "unchanged": "Không đổi"}


def _by_mark(records):
    index = {row["mark"]: row for row in records}
    if len(index) != len(records):
        raise ValueError("CONCRETE_DUPLICATE_MARK")
    return index


def _money(value):
    # Excel only preserves 15 significant digits in numeric cells.
    return value if abs(value) < 10**15 else str(value)


def _totals(group):
    with localcontext() as ctx:
        # Even for a mix of whole and fractional values, keep all digits up to the export.
        ctx.prec = 2 * max(len(r[k]) for r, _ in group for k in ("concrete_m3", "formwork_m2")) + 2
        quantities = [sum(Decimal(r[k]) for r, _ in group).normalize()
                      for k in ("concrete_m3", "formwork_m2")]
    costs = [sum(i[k] for _, i in group) for k in ("concrete_vnd", "formwork_vnd", "total_vnd")]
    return (len(group), *quantities, *costs, max(i["delay_days"] for _, i in group))


def _summary_values(totals):
    count, volume, area, concrete, formwork, total, delay = totals
    return (count, _number(format(volume, "f")), _number(format(area, "f")),
            _money(concrete), _money(formwork), _money(total), delay)


def _summary(book, source, pairs, totals, by_level):
    from openpyxl.styles import Alignment, Font, PatternFill

    groups = defaultdict(list)
    for row, item in pairs:
        groups[row["level"] if by_level else item["wbs"]].append((row, item))
    name, label = ("Theo tầng", "Tầng") if by_level else ("Theo WBS", "Mã WBS")
    note = ("Mỗi cấu kiện tính một lần theo tầng đã gán." if by_level else
            "Gộp các cấu kiện cùng mã công việc (WBS), kể cả khi khác mã BOQ.")
    title = "Khối lượng và giá trị bê tông cốt thép theo " + ("tầng" if by_level else "WBS")
    _sheet(book, name, title,
           source, note + " Số ngày chậm tính theo ngày lịch đến ngày chốt, giả định mọi việc còn mở.",
           [(label, 20), ("Số cấu kiện", 14), ("Bê tông (m³)", 21), ("Cốp pha còn lại (m²)", 21),
            ("Tiền bê tông (VND)", 22), ("Tiền cốp pha (VND)", 22), ("Tổng tiền (VND)", 23),
            ("Chậm tối đa (ngày lịch)", 17)],
           ((key, *_summary_values(_totals(group))) for key, group in groups.items()))
    sheet = book.worksheets[-1]
    # The lot total always covers all marks, even when the reader filters the groups.
    last = sheet.max_row + 1
    for col, value in enumerate(("Toàn lô", *_summary_values(totals)), 2):
        cell = _cell(sheet, last, col, value)
        cell.font = Font(name="Helvetica Neue", size=10, color="104841", bold=True)
        cell.fill = PatternFill("solid", fgColor="D9EFEB")
        cell.alignment = Alignment(horizontal="left" if col == 2 else "right", vertical="center",
                                   indent=1, wrap_text=True)
    sheet.row_dimensions[last].height = 32


def _geometry(book, source, rows, contacts):
    _sheet(book, "Cấu kiện", "Bê tông và cốp pha theo mã cấu kiện", source,
           "Móng và cột tính bốn mặt bên. Dầm tính đáy và hai mặt bên dọc, bỏ hai đầu. "
           "Sàn tính đáy và bốn mặt bên. Cốp pha còn lại bằng diện tích thô trừ tiếp xúc trên các mặt này.",
           [("Mã cấu kiện", 20), ("ID Revit", 26), ("Loại", 14), ("Tầng", 18),
            ("Bê tông (m³)", 21), ("Cốp pha thô (m²)", 21), ("Trừ tiếp xúc (m²)", 21),
            ("Cốp pha còn lại (m²)", 21)],
           ((mark, row["element_id"], _KINDS[row["kind"]], row["level"],
             *(_number(row[k]) for k in ("concrete_m3", "gross_formwork_m2", "contact_m2", "formwork_m2")))
            for mark, row in rows.items()))

    note = ("Mỗi cặp ghi một lần, kể cả khi mặt tiếp xúc không tính cốp pha. "
            "Xem phần khấu trừ riêng ở trang Cấu kiện."
            if contacts else "Không có cặp cấu kiện tiếp xúc trong bản trích.")
    _sheet(book, "Tiếp xúc", "Diện tích tiếp xúc giữa hai cấu kiện", source, note,
           [("Mã cấu kiện A", 21), ("Tầng A", 18), ("Mã cấu kiện B", 21), ("Tầng B", 18),
            ("Diện tích tiếp xúc (m²)", 25)],
           ((c["a"], rows[c["a"]]["level"], c["b"], rows[c["b"]]["level"], _number(c["area_m2"]))
            for c in contacts))


def _prices(book, source, pairs):
    from openpyxl.styles import PatternFill

    _sheet(book, "Giá và tiến độ", "Giá trị và hạn hoàn thành theo cấu kiện", source,
           "BOQ là bảng khối lượng. Tiền bê tông và cốp pha làm tròn riêng đến đồng cho từng cấu kiện. "
           "Giả định mọi việc còn mở. Số ngày chậm tính theo ngày lịch "
           "từ hạn kế hoạch đến ngày chốt, bằng 0 nếu chưa quá hạn.",
           [("Mã cấu kiện", 19), ("Mã WBS", 17), ("Mã BOQ", 17), ("Hạn kế hoạch", 17),
            ("Chậm (ngày lịch)", 15), ("Đơn giá bê tông (VND/m³)", 21),
            ("Đơn giá cốp pha (VND/m²)", 21), ("Tiền bê tông (VND)", 22),
            ("Tiền cốp pha (VND)", 22), ("Tổng tiền (VND)", 23)],
           ((i["mark"], i["wbs"], i["boq"], date.fromisoformat(i["finish"]), i["delay_days"],
             *(_money(i[k]) for k in ("concrete_rate", "formwork_rate", "concrete_vnd",
                                      "formwork_vnd", "total_vnd"))) for _, i in pairs))
    for cell in book.worksheets[-1]["F"][8:]:
        if cell.value > 0:
            cell.fill = PatternFill("solid", fgColor="FFE5CD")


def _comparison(rows, changes):
    for mark, change in changes.items():
        state = change["change"]
        if (mark in rows) == (state == "removed"):
            raise ValueError("CONCRETE_CHANGE_MARK")
        values = []
        for quantity, delta in (("concrete_m3", "delta_m3"), ("formwork_m2", "delta_m2")):
            current = rows[mark][quantity] if mark in rows else "0"
            difference = change[delta]
            with localcontext() as ctx:
                ctx.prec = len(current) + len(difference)
                previous = (Decimal(current) - Decimal(difference)).normalize()
            values.extend((_number(format(previous, "f")), _number(current), _number(difference)))
        yield (mark, _CHANGES[state], *values)


def _changes(book, source, rows, changes):
    note = ("Chênh lệch bằng kỳ này trừ kỳ trước. Suy ra kỳ trước từ chênh lệch. "
            "Mã vắng ở một kỳ tính bằng 0 ở kỳ đó." if changes else
            "Chưa có bản chốt trước để so sánh khối lượng.")
    _sheet(book, "Thay đổi", "Biến động khối lượng so với bản chốt trước", source, note,
           [("Mã cấu kiện", 20), ("Tình trạng", 18),
            ("Bê tông kỳ trước (m³)", 21), ("Bê tông kỳ này (m³)", 21), ("Chênh lệch (m³)", 21),
            ("Cốp pha kỳ trước (m²)", 21), ("Cốp pha kỳ này (m²)", 21), ("Chênh lệch (m²)", 21)],
           _comparison(rows, changes))
    for col in "DEFGHI":
        for cell in book.worksheets[-1][col][8:]:
            if cell.data_type == "n":
                fmt = "#,##0.00#############" if not cell.value or abs(cell.value) >= Decimal("1e-15") else "0.00E+00"
                cell.number_format = f'"+ "{fmt};[Red]"- "{fmt};0' if col in "FI" else fmt


def build(result: dict) -> bytes:
    """Render a read-only review result with stable metadata and no workbook links."""
    from openpyxl import Workbook
    from openpyxl.writer.excel import ExcelWriter
    from examples.lots.concrete_bar_sheet import append_bars

    if (result["status"] != "review_required" or result["write_allowed"] is not False
            or result.get("approved", False) is not False):
        raise ValueError("EXPECTED_DRAFT_CONCRETE")
    rows, items = _by_mark(result["rows"]), _by_mark(result["items"])
    if not rows or rows.keys() != items.keys():
        raise ValueError("CONCRETE_ITEM_MARK")
    pairs = [(row, items[mark]) for mark, row in rows.items()]
    totals = _totals(pairs)
    if (totals[1:3] != (Decimal(result["concrete_m3"]), Decimal(result["formwork_m2"]))
            or totals[5] != result["total_vnd"]):
        raise ValueError("CONCRETE_TOTAL")
    for contact in result["contacts"]:
        a, b = contact["a"], contact["b"]
        if a not in rows or b not in rows or a == b:
            raise ValueError("CONCRETE_CONTACT_MARK")

    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    source = (f"Tài liệu {result['document']} (lần sửa {result['revision']}). "
              f"Ngày chốt {result['as_of']}. Cần rà soát. Chưa phê duyệt. Không ghi vào Revit.")
    if result.get("baseline_revision"):
        source += f" So với bản {result['baseline_revision']} theo Mark."
    _summary(book, source, pairs, totals, by_level=True)
    _geometry(book, source, rows, result["contacts"])
    _prices(book, source, pairs)
    _summary(book, source, pairs, totals, by_level=False)
    _changes(book, source, rows, _by_mark(result["changes"]))
    append_bars(book, source, result)
    for sheet in book:
        sheet.freeze_panes = "C9"
        if sheet.max_row == 8:
            sheet.auto_filter.ref = None

    raw, output = BytesIO(), BytesIO()
    ExcelWriter(book, ZipFile(raw, "w")).save()
    with ZipFile(raw) as archive, ZipFile(output, "w") as target:
        for path in sorted(archive.namelist()):
            info = ZipInfo(path)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, archive.read(path), compress_type=ZIP_DEFLATED)
    return output.getvalue()
