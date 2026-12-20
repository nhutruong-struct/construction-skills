"""Build and verify the COBie review workbook for the checked public sample."""
import argparse
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from textwrap import wrap
from zipfile import BadZipFile, ZipFile

from examples.lots.bbs_workbook import _bytes
from examples.trades.export_xlsx import _cell
from servers import handover_review


WORKBOOK = Path(__file__).resolve().with_name("review.xlsx")
SYSTEM_SEPARATOR = ", "
_SUMMARY = "Summary"
_DATA_LAYOUT = {
    "Facility": ("Cơ sở", (24, 63), "Mỗi dòng là một cơ sở trong hồ sơ bàn giao."),
    "Level": ("Tầng", (33, 54), "Cột facility_name dẫn tới tên cơ sở trong bảng Facility."),
    "Space": ("Không gian", (38, 49), "Cột level_name dẫn tới tên tầng trong bảng Level."),
    "Type": ("Loại thiết bị", (17, 16, 30, 24), "Cột category giữ mã phân loại trong hồ sơ yêu cầu."),
    "Component": ("Thiết bị", (11, 13, 15, 11, 10, 27, 11, 16, 18, 11, 8, 11),
                  "Ngày dạng YYYY-MM-DD. Số đo giữ nguyên chuỗi và đơn vị nguồn. Verified là giá trị đúng/sai."),
    "System": ("Hệ thống", (24, 63),
               "component_names giữ thứ tự nguồn, nối các tên bằng dấu phẩy và một khoảng trắng."),
    "Document": ("Tài liệu", (20, 21, 17, 16, 13),
                 "Cột reference giữ mã tài liệu hướng dẫn (manual) và bảo hành (warranty)."),
}


def _checked_example(review):
    from examples.handover.trial import PROJECT, sample

    checked = handover_review.evaluate(**sample(), profile="cobie", project=PROJECT)
    if not checked["complete"] or (review is not None and review != checked):
        raise ValueError("EXPECTED_CHECKED_PUBLIC_HANDOVER_REVIEW")
    return checked


def _sheet(book, name, title, source, note, columns, widths, rows):
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    sheet = book.create_sheet(name)
    sheet.sheet_view.showGridLines = False
    last_col = len(columns)
    for col, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(col)].width = width

    for row, value, ink, fill, size, height in (
        (1, title, "FFFFFF", "17354A", 18, 35),
        (2, source, "17354A", "E8F1F4", 10, 23),
        (3, note, "5B3A15", "FBF0DE", 10, 33),
    ):
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=last_col)
        cell = _cell(sheet, row, 1, value)
        cell.font = Font(name="Calibri", color=ink, size=size, bold=row == 1)
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        sheet.row_dimensions[row].height = height

    for col, label in enumerate(columns, 1):
        cell = _cell(sheet, 4, col, label)
        cell.font = Font(name="Calibri", color="FFFFFF", size=11, bold=True)
        cell.fill = PatternFill("solid", fgColor="146358")
        cell.alignment = Alignment(vertical="center", indent=1)
    sheet.row_dimensions[4].height = 23

    border = Border(bottom=Side(style="hair", color="C9DBE1"))
    alt = PatternFill("solid", fgColor="F1F6F7")
    for row, values in enumerate(rows, 5):
        lines = 1
        for col, (value, width) in enumerate(zip(values, widths, strict=True), 1):
            cell = _cell(sheet, row, col, value)
            cell.font = Font(name="Calibri", color="17354A", size=11, bold=col == 1)
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            if row % 2 == 0:
                cell.fill = alt
            if isinstance(value, str):
                cell.number_format = "@"
                lines = max(lines, sum(len(wrap(line, max(6, int(width * .9) - 2)))
                                       for line in value.splitlines()))
            elif isinstance(value, bool):
                cell.number_format = "General"
        sheet.row_dimensions[row].height = 8 + 16 * lines

    corner = sheet.cell(sheet.max_row, last_col).coordinate
    if name != _SUMMARY:
        sheet.freeze_panes = "A5"
        sheet.auto_filter.ref = f"A4:{corner}"
    sheet.print_area = f"A1:{corner}"
    sheet.print_options.horizontalCentered = True
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.orientation = "landscape" if name == "Component" else "portrait"
    sheet.page_setup.fitToWidth = sheet.page_setup.fitToHeight = 1
    sheet.page_margins.left = sheet.page_margins.right = .32
    sheet.page_margins.top = sheet.page_margins.bottom = .4


def _summary(book, review, package, source):
    tables = package["tables"]
    counts = [f"{table} {len(rows)}" for table, rows in tables.items()]
    rows = [
        ("Kết quả đối chiếu", f"{review['actual']}/{review['expected']} tài sản khớp phạm vi. "
         f"{review['invalid']} lỗi, {len(review['warnings'])} cảnh báo."),
        ("Cơ sở", tables["Facility"][0]["name"]),
        ("Bản trích · model.json", f"{package['source_id']} · {package['revision']} · Ngày trích {package['observed_on']}"),
        ("Yêu cầu · requirements.json", f"Ngày hiệu lực {package['effective_on']}"),
        ("SHA-256 của equipment.ifc", package["source_sha256"]),
        ("Dấu băm bản trích JSON", package["fingerprints"]["model"]),
        ("Dấu băm yêu cầu JSON", package["fingerprints"]["requirements"]),
        ("Số dòng theo bảng", " · ".join(counts[:4]) + "\n" + " · ".join(counts[4:])),
    ]
    _sheet(book, _SUMMARY, "Phiếu rà soát bàn giao tài sản", source,
           "Dữ liệu giả định. Tập con COBie dùng để rà hồ sơ. Chưa phê duyệt hoặc nhập hệ vận hành.",
           ("Chỉ tiêu", "Kết quả và nguồn"), (32, 79), rows)


def _detail_rows(rows, fields):
    for row in rows:
        yield tuple(SYSTEM_SEPARATOR.join(row[key]) if key == "component_names" else row[key] for key in fields)


def build(review=None) -> bytes:
    """Return stable XLSX bytes for the checked public example, accepting only its review."""
    checked = _checked_example(review)
    package = checked["package"]

    from openpyxl import Workbook

    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.title = "Phiếu rà soát bàn giao tài sản CS-FM-1"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    source = f"Bản nháp · {package['schema']} · {package['project_id']}"
    _summary(book, checked, package, source)
    source += f" · model.json · {package['source_id']} {package['revision']}"
    for table, fields in handover_review.COLUMNS.items():
        title, widths, note = _DATA_LAYOUT[table]
        rows = _detail_rows(package["tables"][table], fields)
        _sheet(book, table, f"{table} · {title}", source, note, fields, widths, rows)
    return _bytes(book)


def verify(raw: bytes) -> None:
    """Compare package parts with the workbook regenerated from the checked sample."""
    expected = build()
    if raw == expected:
        return
    # ZIP headers and compression can differ by platform even when every workbook part matches.
    try:
        with ZipFile(BytesIO(raw)) as saved, ZipFile(BytesIO(expected)) as rebuilt:
            names = rebuilt.namelist()
            if saved.namelist() == names and all(saved.read(name) == rebuilt.read(name) for name in names):
                return
    except (BadZipFile, RuntimeError) as exc:
        raise ValueError("HANDOVER_WORKBOOK_DRIFT") from exc
    raise ValueError("HANDOVER_WORKBOOK_DRIFT")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Refresh the tracked review.xlsx from the checked sample")
    args = parser.parse_args()
    try:
        if args.build:
            WORKBOOK.write_bytes(build())
        raw = WORKBOOK.read_bytes()
        verify(raw)
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))
    print(f"{WORKBOOK.name}: {len(handover_review.COLUMNS) + 1} sheets, SHA-256 {sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
