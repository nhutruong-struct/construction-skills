"""Render a revit_bbs_review draft in memory, without reading or writing a model."""
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Context, Decimal, ROUND_CEILING, localcontext
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.trades.export_xlsx import _cell, _number, _sheet


_ROLES = {"main": "Thép chính", "stirrup": "Thép đai", "distribution": "Thép phân bố"}
_CHANGES = {"added": "Thêm mới", "removed": "Đã bỏ", "changed": "Thay đổi",
            "unchanged": "Không đổi"}
_KG = "#,##0.000"
_MM = "#,##0.00#############"


def _group_key(row):
    return tuple(row[k] for k in ("level", "host_mark", "grade", "diameter_mm", "shape"))


def _check(result):
    if (result["status"] != "review_required" or result["write_allowed"] is not False
            or result.get("approved", False) is not False):
        raise ValueError("EXPECTED_DRAFT_BBS")

    rows = {r["mark"]: r for r in result["rows"]}
    if (not rows or len(rows) != len(result["rows"])
            or len({r["element_id"] for r in rows.values()}) != len(rows)):
        raise ValueError("BBS_MARK_OR_ID")

    groups = defaultdict(lambda: [0, Decimal(0), Decimal(0)])
    for row in rows.values():
        unit, qty = Decimal(row["unit_mm"]), row["quantity"]
        if (qty <= 0 or unit <= 0 or unit * qty != Decimal(row["length_mm"])
                or unit.to_integral_value(rounding=ROUND_CEILING) != row["cut_mm"]):
            raise ValueError("BBS_ROW_LENGTH")
        group = groups[_group_key(row)]
        group[0] += qty
        group[1] += Decimal(row["length_mm"])
        group[2] += Decimal(row["mass_kg"])
    totals = (result["pieces"], Decimal(result["total_length_mm"]), Decimal(result["total_mass_kg"]))
    if tuple(map(sum, zip(*groups.values()))) != totals:
        raise ValueError("BBS_TOTAL")
    for group in result["groups"]:
        if groups.pop(_group_key(group), None) != [
                group["pieces"], Decimal(group["length_mm"]), Decimal(group["mass_kg"])]:
            raise ValueError("BBS_GROUP_TOTAL")
    if groups:
        raise ValueError("BBS_MISSING_GROUP")

    counts = Counter()
    loss = offcut = 0
    if type(result["optimal"]) is not bool or result["kerf_mm"] < 0:
        raise ValueError("BBS_STOCK_INPUT")
    for pattern in result["patterns"]:
        cuts = pattern["cuts_mm"]
        exact = sum(cuts) + (len(cuts) - 1) * result["kerf_mm"] == result["stock_mm"]
        if (not cuts or pattern["loss_mm"] != result["kerf_mm"] * (len(cuts) - int(exact))
                or pattern["offcut_mm"] < 0
                or sum(cuts) + pattern["loss_mm"] + pattern["offcut_mm"] != result["stock_mm"]):
            raise ValueError("BBS_STOCK_BALANCE")
        for mark, cut in zip(pattern["marks"], cuts, strict=True):
            if (mark not in rows or rows[mark]["cut_mm"] != cut
                    or any(rows[mark][k] != pattern[k] for k in ("grade", "diameter_mm"))):
                raise ValueError("BBS_STOCK_MARK")
            counts[mark] += 1
        loss += pattern["loss_mm"]
        offcut += pattern["offcut_mm"]
    if (counts != {m: r["quantity"] for m, r in rows.items()}
            or len(result["patterns"]) != result["stock_count"]
            or (loss, offcut) != (result["loss_mm"], result["offcut_mm"])):
        raise ValueError("BBS_STOCK_TOTAL")
    for lap in result["laps"]:
        a, b = lap["a"], lap["b"]
        if a == b or a not in rows or b not in rows or Decimal(lap["overlap_mm"]) <= 0:
            raise ValueError("BBS_LAP_MARK")
        cap = Decimal(lap["max_center_distance_mm"])
        measured = Decimal(lap["measured_center_distance_mm"])
        diameter = max(Decimal(rows[m]["diameter_mm"]) for m in (a, b))
        rounding = Decimal("0.000002")
        if cap < diameter or not diameter - rounding <= measured <= cap + rounding:
            raise ValueError("BBS_LAP_CENTER_DISTANCE")
    return rows


def _total(sheet, values):
    """Keep the fixed lot total below the range used by Excel's filters."""
    from openpyxl.styles import Alignment, Font, PatternFill

    last = sheet.max_row + 1
    for col, value in enumerate(values, 2):
        cell = _cell(sheet, last, col, value)
        cell.font = Font(name="Helvetica Neue", size=10, color="104841", bold=True)
        cell.fill = PatternFill("solid", fgColor="D9EFEB")
        cell.alignment = Alignment(horizontal="left" if col == 2 else "right", indent=1,
                                   vertical="center", wrap_text=True)
    sheet.row_dimensions[last].height = 32


def _summary(book, source, result, mode, cut_total):
    from openpyxl.styles import Font, PatternFill

    _sheet(book, "Tổng hợp", "Bảng thống kê cốt thép (BBS)", source,
           "Khối lượng lý thuyết dùng khối lượng riêng minh họa 7850 kg/m³. "
           "Làm tròn từng Mark đến 0,001 kg rồi cộng. " + mode,
           [("Chỉ tiêu", 31), ("Giá trị", 23), ("Đơn vị", 14), ("Cách đối chiếu", 61)],
           [("Khối lượng lý thuyết", _number(result["total_mass_kg"]), "kg",
             "Tổng khối lượng các Mark, chưa tính hao đường cắt và phần dư."),
            ("Chiều dài khai triển", _number(result["total_length_mm"]), "mm",
             "Đo theo đường tim, gồm uốn và móc. Không cộng lại phần nối chồng."),
            ("Số thanh", result["pieces"], "thanh", "Cộng số lượng trên từng dòng BBS."),
            ("Số mã thanh", len(result["rows"]), "Mark", "Mỗi mã đại diện một thanh hoặc một bộ thanh đều."),
            ("Số cặp nối chồng", len(result["laps"]), "cặp", "Xem số đo theo cặp Mark ở trang Nối chồng."),
            ("Số cây nguyên", result["stock_count"], "cây", mode),
            ("Chiều dài một cây", result["stock_mm"], "mm", "Chiều dài cây nguyên trong phương án minh họa."),
            ("Tổng chiều dài cây", result["stock_count"] * result["stock_mm"], "mm",
             "Bằng tổng chiều dài cắt cộng hao đường cắt và phần dư."),
            ("Tổng chiều dài cắt", cut_total, "mm", "Làm tròn lên đến mm cho từng thanh rồi cộng."),
            ("Hao mỗi đường cắt", result["kerf_mm"], "mm", "Bỏ nhát cuối nếu vừa khít chiều dài cây."),
            ("Tổng hao đường cắt", result["loss_mm"], "mm", "Số nhát cắt nhân hao mỗi đường cắt."),
            ("Tổng phần dư", result["offcut_mm"], "mm", "Cộng phần dư cuối mỗi cây sau khi trừ hao.")])
    sheet = book.active
    sheet["C9"].number_format = _KG
    for row in (9, 10, 11, 14):
        cell = sheet.cell(row, 3)
        cell.font = Font(name="Helvetica Neue", bold=True, size=12, color="104841")
        cell.fill = PatternFill("solid", fgColor="D9EFEB")


def _schedule(book, source, result):
    _sheet(book, "BBS", "Thống kê cốt thép theo mã thanh (Mark)", source,
           "Mỗi dòng là một thanh hoặc một bộ thanh đều. L là đoạn thẳng (mm), A là góc cung (°), "
           "dấu của A chỉ chiều so với cung đầu, R là bán kính tim (mm). Chiều dài khai triển tính theo "
           "đường tim gồm cả uốn và móc. Chiều dài cắt làm tròn lên đến mm cho từng thanh. "
           "Khối lượng mỗi Mark làm tròn đến 0,001 kg với khối lượng riêng minh họa 7850 kg/m³.",
           [("Mark", 16), ("Cấu kiện", 16), ("Tầng", 15), ("Vai trò", 17), ("Mác thép", 15),
            ("Ø (mm)", 13), ("Mã hình", 15), ("Biên dạng cạnh và cung", 44), ("Số uốn", 12),
            ("Số móc", 12), ("Số thanh", 13), ("Khai triển mỗi thanh (mm)", 21),
            ("Tổng dài (mm)", 21), ("Khối lượng (kg)", 19), ("Cắt mỗi thanh (mm)", 17),
            ("ID thép Revit", 25), ("ID cấu kiện Revit", 25)],
           ((r["mark"], r["host_mark"], r["level"], _ROLES[r["role"]], r["grade"],
             _number(r["diameter_mm"]), r["shape"], r["profile"], r["bends"], r["hooks"],
             r["quantity"], _number(r["unit_mm"]), _number(r["length_mm"]), _number(r["mass_kg"]),
             r["cut_mm"], r["element_id"], r["host_id"]) for r in result["rows"]))
    totals = (result["pieces"], _number(result["total_length_mm"]), _number(result["total_mass_kg"]))
    _total(book["BBS"], ("Toàn lô", *([None] * 9), totals[0], None, *totals[1:], None, None, None))
    book["BBS"].page_setup.paperSize = book["BBS"].PAPERSIZE_A3
    _sheet(book, "Theo nhóm", "Khối lượng cốt thép theo nhóm", source,
           "Gộp theo tầng, mã cấu kiện, mác thép, đường kính và mã hình. "
           "Tổng toàn lô giữ nguyên khi lọc.",
           [("Tầng", 18), ("Cấu kiện", 19), ("Mác thép", 17), ("Ø (mm)", 15), ("Mã hình", 17),
            ("Số thanh", 14), ("Tổng dài (mm)", 22), ("Khối lượng (kg)", 20)],
           ((g["level"], g["host_mark"], g["grade"], _number(g["diameter_mm"]), g["shape"],
             g["pieces"], _number(g["length_mm"]), _number(g["mass_kg"])) for g in result["groups"]))
    _total(book["Theo nhóm"], ("Toàn lô", None, None, None, None, *totals))
    for sheet, col in ((book["BBS"], "O"), (book["Theo nhóm"], "I")):
        for cell in sheet[col][8:]:
            cell.number_format = _KG


def _comparison(rows, changes):
    seen = set()
    for item in changes:
        mark, state = item["mark"], item["change"]
        if mark in seen or (mark in rows) == (state == "removed"):
            raise ValueError("BBS_CHANGE_MARK")
        seen.add(mark)
        row = rows.get(mark, {})
        values = [mark, _CHANGES[state]]
        for key, diff in (("quantity", "delta_pieces"), ("length_mm", "delta_mm"), ("mass_kg", "delta_kg")):
            now, delta = Decimal(row.get(key, 0)), Decimal(item[diff])
            before = now - delta
            if before < 0 or (state == "added" and before) or (state == "unchanged" and delta):
                raise ValueError("BBS_CHANGE_VALUE")
            values.extend(_number(format(v, "f")) for v in (before, now, delta))
        yield values
    if changes and not seen.issuperset(rows):
        raise ValueError("BBS_MISSING_CHANGE")


def _changes(book, source, result, rows):
    if result["baseline_revision"] is None and result["changes"]:
        raise ValueError("BBS_MISSING_BASELINE")
    note = ("Chênh lệch bằng kỳ này trừ kỳ trước. Suy ra kỳ trước từ chênh lệch theo Mark. "
            "Mã vắng ở một kỳ tính bằng 0 ở kỳ đó." if result["baseline_revision"] is not None else
            "Chưa có bản chốt trước để so sánh.")
    _sheet(book, "Thay đổi", "So sánh hai lần sửa theo Mark", source, note,
           [("Mark", 17), ("Tình trạng", 18), ("Thanh kỳ trước", 14), ("Thanh kỳ này", 14),
            ("Chênh (thanh)", 14), ("Dài kỳ trước (mm)", 21), ("Dài kỳ này (mm)", 21),
            ("Chênh (mm)", 21), ("Kỳ trước (kg)", 18), ("Kỳ này (kg)", 18), ("Chênh (kg)", 18)],
           _comparison(rows, result["changes"]))
    for col in "DEFGHIJKL":
        fmt = "#,##0" if col in "DEF" else _MM if col in "GHI" else _KG
        for cell in book["Thay đổi"][col][8:]:
            cell.number_format = f'"+ "{fmt};[Red]"- "{fmt};0' if col in "FIL" else fmt


def _cuts(result):
    # Each index pairs one Mark and one length. Count end-of-stock values only once.
    for stock, pattern in enumerate(result["patterns"], 1):
        for n, (mark, cut) in enumerate(zip(pattern["marks"], pattern["cuts_mm"], strict=True), 1):
            last = n == len(pattern["marks"])
            kerf = result["kerf_mm"]
            loss = pattern["loss_mm"] - (n - 1) * kerf if last else kerf
            yield (stock, pattern["grade"], _number(pattern["diameter_mm"]), n, mark, cut,
                   loss, pattern["loss_mm"] if last else None,
                   pattern["offcut_mm"] if last else None)


def _details(book, source, result, rows, mode, cut_total):
    note = ("Phần chồng đã nằm trong chiều dài hai thanh. Không cộng lại. "
            "Giới hạn khoảng cách tim lấy từ đầu vào, cần đối chiếu với thiết kế."
            if result["laps"] else "Không có cặp nối chồng trong bản trích.")
    _sheet(book, "Nối chồng", "Chiều dài nối chồng theo cặp thanh", source, note,
           [("Mark A", 20), ("Cấu kiện A", 21), ("Mark B", 20), ("Cấu kiện B", 21),
            ("Chiều dài chồng (mm)", 26), ("Giới hạn tim khai báo (mm)", 28),
            ("Khoảng cách tim lớn nhất đo được (mm)", 34)],
           ((p["a"], rows[p["a"]]["host_mark"], p["b"], rows[p["b"]]["host_mark"],
             _number(p["overlap_mm"]), _number(p["max_center_distance_mm"]),
             _number(p["measured_center_distance_mm"])) for p in result["laps"]))
    _sheet(book, "Phương án cắt", "Phân bổ thanh theo cây nguyên", source,
           f"{mode} Cây dài {result['stock_mm']} mm. Hao {result['kerf_mm']} mm mỗi nhát. "
           "Bỏ nhát cuối nếu vừa khít. Hai cột cuối ghi một lần mỗi cây. Không cộng hai cột hao với nhau.",
           [("Cây số", 14), ("Mác thép", 17), ("Ø (mm)", 15), ("Thanh số", 14), ("Mark", 20),
            ("Dài cắt (mm)", 18), ("Hao mỗi thanh (mm)", 17), ("Hao cả cây (mm)", 17),
            ("Dư cuối cây (mm)", 18)], _cuts(result))
    _total(book["Phương án cắt"], ("Toàn lô", None, None, None, None, cut_total,
                                   None, result["loss_mm"], result["offcut_mm"]))


def _bytes(book):
    from openpyxl.drawing.spreadsheet_drawing import SpreadsheetDrawing
    from openpyxl.worksheet._writer import WorksheetWriter
    from openpyxl.writer.excel import ExcelWriter

    class MemoryWriter(ExcelWriter):
        # The default writer stages each worksheet in a temporary file even for BytesIO.
        def write_worksheet(self, ws):
            # Mirror the drawing setup in ExcelWriter before writing the worksheet relationships.
            ws._drawing = SpreadsheetDrawing()
            ws._drawing.charts = ws._charts
            ws._drawing.images = ws._images
            xml = BytesIO()
            writer = WorksheetWriter(ws, out=xml)
            writer.write()
            ws._rels = writer._rels
            self._archive.writestr(ws.path[1:], xml.getvalue())
            self.manifest.append(ws)

    raw, output = BytesIO(), BytesIO()
    MemoryWriter(book, ZipFile(raw, "w")).save()
    with ZipFile(raw) as archive, ZipFile(output, "w") as target:
        for path in sorted(archive.namelist()):
            info = ZipInfo(path)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, archive.read(path), compress_type=ZIP_DEFLATED)
    return output.getvalue()


def build(result: dict, *, diagrams=None) -> bytes:
    """Return a reproducible, formula-free workbook for a validated draft."""
    from openpyxl import Workbook

    with localcontext(Context(prec=132)):
        rows = _check(result)
        book = Workbook()
        book.remove(book.active)
        book.properties.creator = "Construction Skills"
        book.properties.created = book.properties.modified = datetime(2000, 1, 1)
        baseline = result["baseline_revision"]
        comparison = f"So với bản {baseline}." if baseline is not None else "Chưa có bản đối chiếu."
        source = (f"Tài liệu {result['document']} (lần sửa {result['revision']}). {comparison} "
                  "Chờ rà soát. Chưa phê duyệt. Không dùng để gia công. Không ghi vào Revit.")
        mode = ("Số cây tối ưu trong phạm vi dữ liệu đã xét." if result["optimal"] else
                "Số cây ước lượng, chưa xác nhận tối ưu.")
        cut_total = sum(r["cut_mm"] * r["quantity"] for r in rows.values())
        _summary(book, source, result, mode, cut_total)
        _schedule(book, source, result)
        _changes(book, source, result, rows)
        _details(book, source, result, rows, mode, cut_total)
        if "reconciliation" in result:
            _sheet(book, "Đối chiếu Revit", "Chiều dài báo cáo và chiều dài đường tim", source,
                   "Revit làm tròn từng thanh theo bước đã đọc trước khi nhân số lượng. "
                   "Cột chênh lấy tổng Revit trừ đường tim. Bước 0 giữ nguyên chiều dài.",
                   [("Mark", 14), ("Số thanh", 13), ("Bước (mm)", 17), ("Revit (mm)", 22),
                    ("Đường tim (mm)", 24), ("Chênh (mm)", 21)],
                   ((r["mark"], rows[r["mark"]]["quantity"], _number(r["rounding_mm"]),
                     _number(r["revit_total_mm"]), _number(rows[r["mark"]]["length_mm"]),
                     _number(r["difference_mm"])) for r in result["reconciliation"]))
            for cells in book["Đối chiếu Revit"].iter_rows(min_row=9, min_col=4, max_col=6):
                for cell in cells:
                    cell.number_format = _MM
        for sheet in book:
            sheet.freeze_panes = "C9"
            sheet.print_area = sheet.dimensions
            # The fixed twelve-line summary overflowed by two rows on desktop Excel.
            if sheet.title == "Tổng hợp":
                sheet.page_setup.fitToHeight = 1
            sheet.page_margins.left = sheet.page_margins.right = .32
            sheet.page_margins.top = sheet.page_margins.bottom = .42
            sheet.page_margins.header = sheet.page_margins.footer = .18
            if sheet.max_row == 8:
                sheet.auto_filter.ref = None
        if diagrams is not None:
            from examples.lots.bbs_diagrams import append_diagrams
            append_diagrams(book, result, diagrams)
        return _bytes(book)
