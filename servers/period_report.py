"""Additional weekly handoff sheets, appended to a freshly generated controls workbook."""
from io import BytesIO

from servers.pc_charts import _chart
from servers.review_export import _sheet, _stable_workbook
from servers.storage import check


def _crossing(book, result):
    old, now = result["opening"], result["summary"]
    note = "Tuần 30 chốt 24/07/2026 · Tuần 31 chốt 27/07/2026 · BL01 · Mẫu giả định"
    lines = [
        ("Kế hoạch", old["planned"], 0, now["period_planned"], now["planned"], "m²", "Kỹ sư tiến độ"),
        ("Sản lượng mới", old["actual"], result["adjustment"], now["period_actual"], now["actual"], "m²", "Kỹ sư thi công"),
        ("Nghiệm thu", old["accepted"], 0, now["period_accepted"], now["accepted"], "m²", "QA/QC"),
        ("Chờ nghiệm thu", old["pending"], result["adjustment"], now["period_actual"] - now["period_accepted"],
         now["pending"], "m²", "QS và QA/QC"),
        ("Còn thi công", old["remaining"], -result["adjustment"], -now["period_actual"], now["remaining"], "m²", "Chỉ huy trưởng"),
    ]
    check(all(line[1] + line[2] + line[3] == line[4] for line in lines), "PERIOD_TABLE_MISMATCH")
    ws = _sheet(book, "Chốt hai tuần", note,
                ["Chỉ tiêu", "W30 đã chốt", "Điều chỉnh hồi tố", "Phát sinh W31", "Chốt W31", "Đơn vị", "Người kiểm"], lines)
    book.move_sheet(ws, offset=1-len(book.sheetnames))
    book.active = 0
    return ws


def _alternatives(book, result):
    from openpyxl.chart import BarChart
    sheet = _sheet(book, "Nhân lực ngày", "Tổng người của hai mũi theo từng ngày làm việc · Nghỉ 29/07 và cuối tuần",
                   ["Ngày", "Xong sớm", "Giảm đỉnh"],
                   [(row["day"], row["finish"], row["peak"]) for row in result["daily"]])
    chart = BarChart()
    chart.type = "col"
    _chart(sheet, chart, "Nhân lực dự kiến theo ngày", "Người", 2, 3, 1)
    labels = {"finish": "Xong sớm", "peak": "Giảm đỉnh", "blocked": "Trần 7 người"}
    costs = []
    ids = {step["stage"]: step["response"] for step in result["steps"]}
    for name, option in result["scenarios"].items():
        solution = option["solution"] or {}
        wall = solution.get("activities", {}).get("001", {})
        costs.append((labels[name], "Khả thi trên lưới" if option["feasible"] else "Không có lịch khả thi",
                      solution.get("finish"), solution.get("peak"), solution.get("cost_vnd"),
                      wall.get("mode"), wall.get("people"), ids[name]["scenario_id"]))
    _sheet(book, "So lịch hai mũi", "Chi phí giả định theo phương án · Giới hạn 5 ca · Chưa điều động",
           ["Mục tiêu", "Kết quả", "Hoàn thành", "Đỉnh người", "Chi phí VND", "Mã cách làm 001",
            "Người ở mũi 001", "Mã kịch bản"], costs)
    risk = result["risk"]
    _sheet(book, "Cần quyết định", "Bản nháp chuyển PM xem xét. Các mã nguồn nằm trong kho thử của lần chạy.",
           ["Người kiểm", "Việc cần đối chiếu", "Mã nguồn", "Đối chiếu thêm"],
           [[d["owner"], d["item"], d["source"], d.get("comparison")] for d in result["decisions"]])
    _sheet(book, "Lịch và rủi ro", "Mô phỏng thời lượng còn lại trước khi cân bằng người · Không thay lịch gốc",
           ["Phạm vi", "Giá trị", "Căn cứ"],
           [("Lịch công việc", result["calendar_uid"], "Lịch DAY giả định, ca 08–16 giờ, UTC+07"),
            ("Số lần thử", risk["trials"], "Hạt giống " + str(risk["seed"])),
            ("Mốc đối chiếu", risk["target"], "CPM phương án A"),
            ("Lượt muộn", risk["late_trials"], risk["report_id"]),
            ("P50", risk["p50"], risk["report_id"]), ("P80", risk["p80"], risk["report_id"]),
            *[(n["description"], n["status"], n["reason"]) for n in result["unsupported"]]])


def _evidence(book, result, period):
    records = []
    for row in period["rows"]:
        records.append((row["subject"], row["rule"], row["detail"], row.get("recipient"),
                        row.get("links"), result["period_id"]))
    _sheet(book, "Căn cứ kỳ", "Kiểm từng mã dòng trong period.json và dấu nguồn trong trace.sources.",
           ["Đối tượng", "Phép kiểm", "Giải trình", "Người nhận", "Bảng và dòng", "Mã đối chiếu"], records)
    _sheet(book, "Chuỗi lệnh", "Mỗi dòng dẫn tới đúng lần chạy trong kho thử. Mở chain.json để xem đầy đủ đối số.",
           ["Bước", "Lệnh", "Mã kết quả", "Mã báo cáo", "SHA-256 báo cáo"],
           [[s["stage"], s["tool"], s["response"].get("result_id") or s["response"].get("scenario_id")
             or s["response"].get("schedule_id"), s["response"].get("report_id"), s.get("report_sha256")]
            for s in result["steps"]])


def workbook(controls_bytes, result, period):
    """Input bytes come only from the current Hub report, never an external workbook."""
    if controls_bytes is None:
        return None
    from openpyxl import load_workbook
    book = load_workbook(BytesIO(controls_bytes), keep_links=False)
    try:
        _crossing(book, result)
        _alternatives(book, result)
        _evidence(book, result, period)
        return _stable_workbook(book)
    finally:
        book.close()
