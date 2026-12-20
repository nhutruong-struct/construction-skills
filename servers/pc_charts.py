"""Additional workbook views of the dated evidence retained in a controls report."""
from servers.review_export import _sheet


def _chart(ws, chart, title, unit, first, last, category):
    from openpyxl.chart import Reference
    from openpyxl.utils import get_column_letter

    chart.title, chart.y_axis.title = title, unit
    chart.height, chart.width = 9, 19
    chart.legend.position = "b"
    chart.y_axis.scaling.min = 0
    chart.display_blanks = "gap"
    chart.add_data(Reference(ws, min_col=first, max_col=last, min_row=4, max_row=ws.max_row),
                   titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=category, min_row=5, max_row=ws.max_row))
    for series, color in zip(chart.series, ("395A88", "14766C", "C16C2E")):
        series.graphicalProperties.solidFill = color
        series.graphicalProperties.line.solidFill = color
    anchor = "A" + str(ws.max_row + 2) if ws.max_row <= 15 else get_column_letter(ws.max_column + 2) + "4"
    ws.add_chart(chart, anchor)


def append(book, document):
    from openpyxl.chart import BarChart, LineChart

    data = document["data"]
    scope = data["scope"]
    stamp = f'{scope["project"]} · {scope["revision"]} · Chốt {scope["as_of"]} · '
    curve = data["curve"]
    fields = ("Day", "TaskUID", "BOQ", "Area", "Unit", "planned", "actual", "accepted")
    ws = _sheet(book, "Lũy kế", stamp + "Để trống ngày thiếu số liệu. Tách từng việc và đơn vị.",
                ["Ngày", "TaskUID", "BOQ", "Vị trí", "Đơn vị", "Kế hoạch", "Làm mới", "Nghiệm thu"],
                ([r.get(k) for k in fields] for r in curve))
    if document["summary"]["work_items"] == 1 and 2 <= len(curve) <= 366:
        _chart(ws, LineChart(), "Khối lượng lũy kế", curve[0]["Unit"], 6, 8, 1)

    assignments = sorted(data["crew_shifts"], key=lambda r: (r["Day"], r["Start"], r["ResourceUID"]))
    ws = _sheet(book, "Nhân lực", stamp + "Từng phân công trong kỳ. Kiểm dòng quá tải trước khi dùng.",
                ["Ngày · ca · tổ", "TaskUID", "Mã phân công", "Bắt đầu", "Kết thúc", "Số người",
                 "Giờ công kế hoạch", "Giờ công thực tế"],
                ([f'{r["Day"]} · {r["Shift"]} · {r["ResourceUID"]}', r["TaskUID"], r["subject"],
                  r["Start"], r["End"], r["People"], r["PlannedHours"], r["ActualHours"]] for r in assignments))
    if 0 < len(assignments) <= 60:
        chart = BarChart()
        chart.type = "col"
        _chart(ws, chart, "Nhân lực theo phân công", "Người", 6, 6, 1)

    scenarios = data["scenarios"]
    fields = ("option", "TaskUID", "BOQ", "Area", "people", "shifts", "due_shifts", "late_shifts",
              "added_hours_by_due", "deadline", "forecast_finish", "detail")
    ws = _sheet(book, "Phương án", stamp + "So từng mũi. Chưa điều chuyển nhân lực hoặc thay lịch gốc.",
                ["Phương án", "TaskUID", "BOQ", "Vị trí", "Người", "Ca cần", "Ca đến hạn", "Ca muộn",
                 "Giờ công tăng đến hạn", "Hạn cơ sở", "Dự báo", "Nhận xét"],
                ([r[k] for k in fields] for r in scenarios))
    if (document["summary"]["work_items"] == 1 and 1 < len(scenarios) <= 20
            and all(r["shifts"] and r["due_shifts"] is not None for r in scenarios)):
        chart = BarChart()
        chart.type = "col"
        _chart(ws, chart, "Số ca theo phương án", "Ca", 6, 7, 1)

    _sheet(book, "Việc mở", stamp + "Đối chiếu với bảng chi tiết trước khi bàn giao.",
           ["Phạm vi", "Quy tắc", "Việc cần kiểm", "Người nhận", "Trạng thái", "Nguồn"],
           ([r[k] for k in ("subject", "rule", "detail", "owner", "status", "source_id")]
            for r in data["open_items"]))
    _sheet(book, "Dự thảo điều chỉnh", stamp + "Chỉ nêu những mốc thay đổi. Chờ người phụ trách xem xét.",
           ["TaskUID", "BOQ", "Vị trí", "Phương án", "Trước", "Dự kiến", "Căn cứ", "Người kiểm",
            "Trạng thái", "Nguồn"],
           ([r[k] for k in ("TaskUID", "BOQ", "Area", "option", "previous", "proposed", "reason",
                            "reviewer", "status", "source_id")] for r in data["draft_changes"]))
