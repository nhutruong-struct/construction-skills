"""Render one BBS revision and its three public stock scenarios in memory."""
from datetime import date, datetime

from examples.lots.bbs_workbook import _bytes, _total
from examples.trades.export_xlsx import _number, _sheet


_MODES = ("stock", "empty", "missing")
_LABELS = ("Có tồn, đủ giá", "Kho rỗng, đủ giá", "Có tồn, thiếu giá")
_LOT_STATUS = {"available": "Khả dụng", "reserved": "Đã giữ", "blocked": "Bị khóa"}
_DRAFT = "Chờ QS kiểm. Không ghi kho, đặt mua hoặc phê duyệt gia công."


def _summary(book, source, results):
    def fields(section, key):
        return tuple(result[section][key] for result in results)

    _sheet(book, "Tổng hợp", "Đối chiếu tồn thép, cắt và chi phí", source,
           "Ba tình huống dùng cùng một BBS. Chi tiết các trang sau dùng tình huống Có tồn, đủ giá. "
           "Mục tiêu cắt là ít cây mới nhất, sau đó ít chiều dài đầu vào nhất. "
           "Ô tiền trống khi thiếu căn cứ tính. " + _DRAFT,
           [("Chỉ tiêu", 33), *((label, 22) for label in _LABELS)],
           [("Số thanh cần cắt", *fields("balance", "pieces")),
            ("Cây dùng từ tồn", *fields("balance", "inventory_count")),
            ("Cây mới cần mua", *fields("balance", "new_count")),
            ("Tổng dài đầu vào (mm)", *fields("balance", "input_mm")),
            ("Tổng dài thanh cắt (mm)", *fields("balance", "cut_mm")),
            ("Hao đường cắt (mm)", *fields("balance", "loss_mm")),
            ("Dư cuối cây (mm)", *fields("balance", "offcut_mm")),
            ("Tiền mua cây mới (VND)", *fields("cost", "purchase_vnd")),
            ("Tiền cắt (VND)", *fields("cost", "cutting_vnd")),
            ("Tổng tiền (VND)", *fields("cost", "total_vnd")),
            ("Căn cứ tính tiền", *("Đủ giá" if r["cost"]["complete"] else "Thiếu giá cây mới"
                                    for r in results)),
            ("Mức tối ưu", *("Đã chứng minh" if r["optimal"] else "Chưa chứng minh"
                             for r in results)),
            ("Nguồn tồn", *(r["inventory_source"] for r in results)),
            ("Nguồn giá", *(r["price_source"] for r in results))])
    book["Tổng hợp"].page_setup.fitToHeight = 1


def _lots(book, source, result):
    _sheet(book, "Lô tồn", "Đối chiếu cây tồn theo lô", source,
           "Số cây sau phương án bằng số cây ghi nhận trừ số cây đề xuất dùng. "
           "Phần dư sau cắt nằm ở trang Phương án cắt. " + _DRAFT,
           [("Mã lô", 16), ("Mác thép", 17), ("Ø (mm)", 12), ("Dài mỗi cây (mm)", 15),
            ("Trạng thái lô", 16), ("Cây ghi nhận", 13), ("Cây đề xuất dùng", 15),
            ("Cây còn lại", 13)],
           ((lot["lot_id"], lot["grade"], _number(lot["diameter_mm"]), lot["length_mm"],
             _LOT_STATUS[lot["status"]], lot["quantity"], lot["used"], lot["remaining"])
            for lot in result["balance"]["lots"]))


def _cuts(book, source, result):
    rows = []
    for number, bar in enumerate(result["patterns"], 1):
        cuts = " | ".join(f"{mark} · {cut}" for mark, cut in
                          zip(bar["marks"], bar["cuts_mm"], strict=True))
        rows.append((number, bar["lot_id"] or "Cây mới", bar["grade"],
                     _number(bar["diameter_mm"]), bar["length_mm"], cuts,
                     sum(bar["cuts_mm"]), bar["loss_mm"], bar["offcut_mm"]))

    _sheet(book, "Phương án cắt", "Phân bổ thanh theo cây", source,
           f"Đầu vào = cắt + hao + dư. Hao {result['kerf_mm']} mm/nhát. Bỏ nhát cuối nếu vừa khít. "
           + _DRAFT,
           [("Cây số", 10), ("Lô tồn / cây mới", 16), ("Mác thép", 16), ("Ø (mm)", 10),
            ("Đầu vào (mm)", 13), ("Mark · dài cắt (mm)", 31), ("Cắt (mm)", 11),
            ("Hao (mm)", 11), ("Dư (mm)", 11)], rows)
    balance = result["balance"]
    _total(book["Phương án cắt"], ("Toàn lô", None, None, None, balance["input_mm"], None,
                                 balance["cut_mm"], balance["loss_mm"], balance["offcut_mm"]))


def _cost(book, source, result):
    cost, balance = result["cost"], result["balance"]
    _sheet(book, "Tiền theo quy cách", "Tiền mua cây mới và phí cắt", source,
           f"Giá áp cho cây mới dài {result['stock_mm']} mm. Phí cắt {result['cut_vnd']} VND/thanh. "
           "Cây tồn không tính tiền mua mới. Ô tiền trống khi thiếu căn cứ tính. " + _DRAFT,
           [("Mác thép", 16), ("Ø (mm)", 10), ("Cây tồn dùng", 13), ("Cây mới", 11),
            ("Thanh cắt", 12), ("Giá cây mới (VND/cây)", 17), ("Tiền mua (VND)", 15),
            ("Tiền cắt (VND)", 15), ("Tổng tiền (VND)", 16)],
           ((r["grade"], _number(r["diameter_mm"]), r["inventory_count"], r["new_count"],
             r["pieces"], r["bar_vnd"], r["purchase_vnd"], r["cutting_vnd"], r["total_vnd"])
            for r in cost["by_size"]))
    _total(book["Tiền theo quy cách"], ("Toàn lô", None, balance["inventory_count"],
                                      balance["new_count"], balance["pieces"], None,
                                      cost["purchase_vnd"], cost["cutting_vnd"], cost["total_vnd"]))


def build(modes: dict) -> bytes:
    """Return one formula-free XLSX snapshot of the three validated scenario outputs."""
    from openpyxl import Workbook

    results = tuple(modes[mode]["output"] for mode in _MODES)
    stock = results[0]
    source_keys = ("document", "revision", "as_of")
    source_values = tuple(stock[k] for k in source_keys)
    for result in results:
        if (tuple(result[k] for k in source_keys) != source_values
                or result["status"] != "review_required" or result["write_allowed"] is not False):
            raise ValueError("EXPECTED_ONE_DRAFT_BBS_REVISION")

    document, revision, as_of = source_values
    day = date.fromisoformat(as_of).strftime("%d/%m/%Y")
    source = (f"Bản trích BBS {document}, lần sửa {revision}. Mốc {day}. "
              "Tồn kho và giá là dữ liệu giả định.")
    details = (f"{source} Có tồn, đủ giá. Nguồn tồn {stock['inventory_source']}, "
               f"nguồn giá {stock['price_source']}.")
    book = Workbook()
    book.remove(book.active)
    book.properties.creator = "Construction Skills"
    book.properties.created = book.properties.modified = datetime(2000, 1, 1)
    _summary(book, source, results)
    _lots(book, details, stock)
    _cuts(book, details, stock)
    _cost(book, details, stock)
    for sheet in book:
        sheet.freeze_panes = "C9"
        sheet.print_area = f"A1:{sheet.cell(sheet.max_row, sheet.max_column).coordinate}"
        sheet.print_options.horizontalCentered = True
        sheet.page_margins.left = sheet.page_margins.right = 0.3
        sheet.page_margins.top = sheet.page_margins.bottom = 0.35
    return _bytes(book)
