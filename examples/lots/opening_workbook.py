"""Add insert and quantity details to the offline Revit lot draft."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.lots import workbook
from examples.trades.export_xlsx import _number, _sheet


_KINDS = {"door": "Cửa", "opening": "Lỗ mở"}
_MEASURES = (
    ("gross_m2", "Diện tích thô (m²)"), ("gross_m3", "Thể tích thô (m³)"),
    ("openings_m2", "Tổng diện tích lỗ (m²)"), ("deducted_m2", "Trừ trong BOQ (m²)"),
    ("physical_m2", "Vật lý (m²)"), ("physical_m3", "Vật lý (m³)"),
    ("boq_m2", "BOQ (m²)"), ("boq_m3", "BOQ (m³)"),
    ("difference_m2", "Chênh lệch (m²)"), ("difference_m3", "Chênh lệch (m³)"),
)


def _insert_rows(inserts, walls):
    hosts = {}
    for item in inserts:
        wall, key = item["host_id"], item["insert_id"]
        if wall not in walls or key in hosts or key in walls:
            raise ValueError("LOT_INSERT_IDS")
        hosts[key] = wall
        deducted = key in walls[wall]["deducted_ids"]
        yield (wall, key, _KINDS[item["kind"]], item["width_mm"], item["height_mm"],
               item["x_mm"], item["y_mm"], "Có" if deducted else "Không")
    for wall, row in walls.items():
        ids = row["deducted_ids"]
        if len(set(ids)) != len(ids) or any(hosts.get(key) != wall for key in ids):
            raise ValueError("LOT_DEDUCTED_IDS")


def build(result: dict) -> bytes:
    """Extend the validated four-sheet draft in memory, without recalculating BOQ."""
    from openpyxl import load_workbook
    from openpyxl.writer.excel import ExcelWriter

    book = load_workbook(BytesIO(workbook.build(result)))
    walls = workbook._by_wall(result["reconciliation"])
    checked = result["revit"]["checked_ids"]
    if walls.keys() != set(checked) or walls.keys() != {r["wall_id"] for r in result["quantities"]}:
        raise ValueError("LOT_RECONCILIATION_IDS")

    # The original title describes solid walls only.
    book["Đọc từ Revit"]["B2"] = "Số đo và mã tường từ Revit (bản nháp mẫu)"
    source = book.active["B5"].value
    rule = result.get("deduction")
    if rule:
        mode = rule["mode"]
        if mode in ("above", "at_least"):
            sign = ">" if mode == "above" else "≥"
            text = f"Trừ từng ô có diện tích {sign} {rule['threshold_m2'].replace('.', ',')} m²."
        else:
            text = {"all": "Trừ tất cả các ô.", "none": "Không trừ ô nào."}[mode]
        for page in (book.active, book["Đọc từ Revit"]):
            page["B6"] = text + " " + page["B6"].value
            page.row_dimensions[6].height += 16
    else:
        text = "Xem quy tắc trừ trong hồ sơ nguồn."
    _sheet(book, "Cửa và lỗ mở", "Kích thước và vị trí cửa, lỗ mở theo tường", source,
           "Đo từ góc dưới trái mặt tường đến góc dưới trái của lỗ. X sang phải, Y lên trên. "
           "Cột cuối cho biết lỗ có được trừ trong bảng khối lượng (BOQ) hay không. " + workbook._WARNING,
           [("ID tường", 22), ("ID cửa hoặc lỗ", 22), ("Loại", 14), ("Rộng (mm)", 15),
            ("Cao (mm)", 15), ("X (mm)", 14), ("Y (mm)", 14), ("Trừ trong BOQ?", 18)],
           _insert_rows(result["inserts"], walls))

    _sheet(book, "Đối soát khối lượng", "Khối lượng tường theo hình học và BOQ", source,
           text + " Khối lượng vật lý trừ tất cả cửa và lỗ mở. BOQ chỉ trừ các ID ở cột cuối. "
           "Chênh lệch bằng khối lượng BOQ trừ khối lượng vật lý. " + workbook._WARNING,
           [("ID tường", 22), *((label, 20) for _, label in _MEASURES), ("ID đã trừ trong BOQ", 36)],
           ((wall, *(_number(walls[wall][key]) for key, _ in _MEASURES),
             ", ".join(walls[wall]["deducted_ids"]) or None) for wall in checked))
    sheet = book["Đối soát khối lượng"]
    sheet.freeze_panes = "C9"
    for row in sheet.iter_rows(min_row=9, min_col=3, max_col=2 + len(_MEASURES)):
        for cell in row:
            if cell.data_type == "n":
                cell.number_format = "#,##0.00##########"

    # As in workbook.build, keep both the document and ZIP timestamps fixed.
    raw, output = BytesIO(), BytesIO()
    ExcelWriter(book, ZipFile(raw, "w")).save()
    with ZipFile(raw) as archive, ZipFile(output, "w") as target:
        for path in sorted(archive.namelist()):
            info = ZipInfo(path)
            info.create_system = 0  # Same bytes on Windows and Linux as the published samples.
            target.writestr(info, archive.read(path), compress_type=ZIP_DEFLATED)
    return output.getvalue()
