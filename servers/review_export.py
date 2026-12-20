"""Local draft exports for the read-only professional review tools."""
import csv
from datetime import datetime
from io import BytesIO, StringIO
import json
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from servers.storage import MAX_FILE, check

COLUMNS = ("subject", "rule", "outcome", "detail")
MAX_CELLS = 400_000
BAD_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def cell(value):
    """Preserve identifiers and numbers. Never turn source text into a formula."""
    if value is None or type(value) in (int, float, bool):
        return str(value) if type(value) is int and abs(value) >= 10**15 else value
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
    check(len(value) <= 32000 and not BAD_CHARS.search(value), "UNEXPORTABLE_REVIEW_CELL")
    return value


def _safe_csv(value):
    value = cell(value)
    if isinstance(value, str) and (value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠"))
                                   or value.startswith(("\t", "\n", "\r"))):
        return "'" + value
    return value


def columns(rows):
    keys = set().union(*(r.keys() for r in rows)) if rows else set()
    result = [*COLUMNS, *sorted(keys.difference(COLUMNS))]
    check(len(result) <= 192 and len(rows) * len(result) <= MAX_CELLS, "SPLIT_REVIEW_EXPORT")
    return result


def draft_csv(rows):
    keys = columns(rows)
    buf = StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow([_safe_csv(k) for k in keys])
    for row in rows:
        writer.writerow(_safe_csv(row.get(k)) for k in keys)
        check(buf.tell() <= MAX_FILE, "SPLIT_REVIEW_EXPORT")
    raw = buf.getvalue().encode("utf-8-sig")
    check(len(raw) <= MAX_FILE, "SPLIT_REVIEW_EXPORT")
    return raw


def _stable_workbook(book):
    """The same source data must yield the same ZIP, including workbook metadata."""
    now = datetime(2000, 1, 1)
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = now
    buf = BytesIO()
    book.save(buf)
    out = BytesIO()
    with ZipFile(buf) as src, ZipFile(out, "w") as dest:
        for name in sorted(src.namelist()):
            raw = src.read(name)
            if name == "docProps/core.xml":
                raw = re.sub(rb"(<dcterms:modified[^>]*>)[^<]+", rb"\g<1>2000-01-01T00:00:00Z", raw)
            info = ZipInfo(name, (2000, 1, 1, 0, 0, 0))
            info.create_system = 3
            dest.writestr(info, raw, compress_type=ZIP_DEFLATED)
    return out.getvalue()


def _sheet(book, title, note, headers, lines):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    sheet = book.create_sheet(title)
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.print_title_rows = "1:4"
    sheet.sheet_properties.tabColor = "15786D"
    sheet.freeze_panes = "B5"
    widths = [max(15, min(72, len(k) + 5)) for k in headers]
    for idx, caption in enumerate((title + "   /   BẢN NHÁP", note), 1):
        sheet.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=max(3, len(headers)))
        c = sheet.cell(idx, 1, caption)
        c.font = Font(name="Calibri", size=15 if idx == 1 else 11, bold=idx == 1, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="153A4A" if idx == 1 else "166B65")
        c.alignment = Alignment(vertical="center", indent=1, wrap_text=True)
        sheet.row_dimensions[idx].height = 32
    colors = {"fail": "932D26", "warning": "975615", "unknown": "755408", "pass": "116048"}
    fills = [PatternFill("solid", fgColor=code) for code in ("E2F1F0", "FFFFFF", "F2F6F9")]
    header_font = Font(name="Calibri", size=11, bold=True, color="153A4A")
    font = Font(name="Calibri", size=11, color="163444")
    align = Alignment(vertical="center", wrap_text=True)
    sheet.row_dimensions[4].height = 28
    for j, key in enumerate(headers, 1):
        c = sheet.cell(4, j)
        c.value = cell(key)
        c.data_type = "s"
        c.fill, c.font, c.alignment = fills[0], header_font, align
    for i, values in enumerate(lines, 5):
        height = 23
        for j, raw in enumerate(values, 1):
            if raw is None:
                continue
            value = cell(raw)
            c = sheet.cell(i, j)
            c.value = value
            if isinstance(value, str):
                c.data_type = "s"
            elif type(value) in (int, float):
                c.number_format = "#,##0" if type(value) is int else "#,##0.00####"
            c.fill, c.font, c.alignment = fills[1 + i % 2], font, align
            if headers[j-1] == "outcome" and value in colors:
                c.font = Font(name="Calibri", size=11, bold=True, color=colors[value])
            size = len(str(value))
            widths[j-1] = max(widths[j-1], min(66, size + 3))
            height = max(height, min(126, 17 * (1 + size // 55)))
        sheet.row_dimensions[i].height = height
    for j, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(j)].width = width
    sheet.auto_filter.ref = f"A4:{get_column_letter(len(headers))}{sheet.max_row}"
    return sheet


def _progress_charts(book, summary):
    from openpyxl.chart import BarChart, Reference

    categories = [("Kế hoạch", "planned"), ("Thực hiện", "actual"), ("Nghiệm thu", "accepted")]
    if not all(type(summary.get(key)) in (int, float) for _, key in categories):
        return
    title = "Khối lượng đến ngày chốt"
    ws = _sheet(book, "Tiến độ", "So sánh các số liệu cùng phạm vi và đơn vị",
                ["Chỉ tiêu", "Khối lượng"], [(label, summary[key]) for label, key in categories])
    ws.column_dimensions["C"].width = 28
    chart = BarChart()
    chart.type, chart.title, chart.legend = "col", title, None
    chart.add_data(Reference(ws, min_row=4, max_row=7, min_col=2), titles_from_data=True)
    chart.set_categories(Reference(ws, min_row=5, max_row=7, min_col=1))
    chart.series[0].graphicalProperties.solidFill = "14766C"
    chart.y_axis.scaling.min = 0
    ws.add_chart(chart, "A10")
    ws.print_area = "A1:J27"


def draft_workbook(document):
    try:
        from openpyxl import Workbook
    except ImportError:
        return None
    book = Workbook()
    book.remove(book.active)
    rows, trace = document["rows"], document["trace"]
    keys = columns(rows)
    summary = dict(document["summary"])
    context = document.get("data", {}).get("assignment")
    if isinstance(context, dict) and context.get("mode") in ("sample", "project"):
        summary.update({"review_" + k: context[k] for k in ("mode", "project", "scope", "revision", "as_of")})
    _sheet(book, "Tổng hợp", trace["tool"] + "  ·  Cần người phụ trách kiểm tra",
           ["Chỉ tiêu", "Giá trị", "Ghi chú"],
           [(key, value, "Chưa xác định" if value is None else None) for key, value in sorted(summary.items())])
    _sheet(book, "Đối chiếu", "Lọc theo outcome để xem sai lệch và nội dung cần xác minh",
           keys, ([row.get(k) for k in keys] for row in rows))
    _sheet(book, "Nguồn", "Đối chiếu mã nguồn và lần sửa trước khi bàn giao",
           ["Mã nguồn", "Định dạng", "SHA-256"],
           [(row["id"], row["kind"], row["sha256"]) for row in trace["sources"]])
    if trace["tool"] == "project_controls_report":
        from servers.pc_charts import append
        _progress_charts(book, summary)
        append(book, document)
    try:
        return _stable_workbook(book)
    finally:
        book.close()
