"""Append the submitted straight bars to the concrete workbook in memory."""
from decimal import Context, Decimal, localcontext

from examples.trades.export_xlsx import _cell, _number, _sheet


def append_bars(book, source, result):
    """Keep older reports without a steel schedule unchanged."""
    if "bars" not in result:
        return

    from openpyxl.styles import Alignment, Font, PatternFill

    bars = result["bars"]
    if len({bar["element_id"] for bar in bars}) != len(bars):
        raise ValueError("CONCRETE_DUPLICATE_BAR_ID")
    if "rows" in result:
        hosts = {row["element_id"]: row["mark"] for row in result["rows"]}
        if any(hosts.get(bar["host_id"]) != bar["mark"] for bar in bars):
            raise ValueError("CONCRETE_BAR_HOST_MARK")
    with localcontext(Context(prec=132)):
        for key in ("length_mm", "mass_kg"):
            if sum(Decimal(bar[key]) for bar in bars) != Decimal(result["total_" + key]):
                raise ValueError("CONCRETE_BAR_TOTAL")

    note = ("Chỉ tính các thanh thẳng song song trục trong bản trích. " if bars else
            "Bản trích chưa có dữ liệu thanh. Cần kiểm tra lại phạm vi trích xuất. ")
    note += ("Khối lượng lý thuyết dùng đường kính danh nghĩa và khối lượng riêng minh họa "
             "7850 kg/m³, làm tròn từng thanh đến 0,001 kg rồi cộng. "
             "Không tính thêm móc, nối hoặc hao hụt. Cốt thép chưa nằm trong tổng tiền.")
    _sheet(book, "Cốt thép", "Thống kê thanh thép thẳng", source, note,
           [("Mã cấu kiện", 19), ("ID cấu kiện Revit", 25), ("ID thanh Revit", 25),
            ("Điểm đầu X, Y, Z (mm)", 24), ("Điểm cuối X, Y, Z (mm)", 24),
            ("Đường kính d (mm)", 19), ("Chiều dài (mm)", 20), ("Khối lượng (kg)", 20)],
           ((r["mark"], r["host_id"], r["element_id"],
             ", ".join(map(str, r["start_mm"])), ", ".join(map(str, r["end_mm"])),
             _number(r["diameter_mm"]), _number(r["length_mm"]), _number(r["mass_kg"]))
            for r in bars))
    sheet = book.worksheets[-1]
    if not bars:
        sheet.auto_filter.ref = None
        return

    # Keep the total for all submitted bars outside the filter range.
    last = sheet.max_row + 1
    totals = (f"Tổng {len(bars)} thanh", None, None, None, None, None,
              _number(result["total_length_mm"]), _number(result["total_mass_kg"]))
    for col, value in enumerate(totals, 2):
        cell = _cell(sheet, last, col, value)
        cell.font = Font(name="Helvetica Neue", size=10, color="104841", bold=True)
        cell.fill = PatternFill("solid", fgColor="D9EFEB")
        cell.alignment = Alignment(horizontal="left" if col == 2 else "right", vertical="center",
                                   indent=1, wrap_text=True)
    sheet.row_dimensions[last].height = 32
    for cell in sheet["I"][8:]:
        if cell.data_type == "n":
            cell.number_format = "#,##0.000"
