"""Synthetic examples for allocation, meeting follow-up and a two-period forecast."""

from copy import deepcopy


def _allocation():
    front = dict(work_day="2026-07-29", shift="S1", work_revision="W02", unit="m2")
    fronts = [dict(front, id=key, zone=zone, work_id=work, reported=quantity, crew_ref=record)
              for key, zone, work, quantity, record in (("M01", "B1", "TRAT", 30, "NK-01#2"),
                                                        ("M02", "B2", "TRAT", 25, "NK-02#2"),
                                                        ("M03", "B3", "XAY", 10, "NK-03#2"))]
    cert = dict(work_day=front["work_day"], accepted_on="2026-07-30", shift="S1", line_no="01",
                issue="NT01", unit="m2", confirmed=True)
    certificates = [dict(cert, id="BB50", record_no="BB-50", accepted=50),
                    dict(cert, id="BB10", record_no="BB-10", accepted=10)]
    allocations = [
        dict(id=f"PB-{index}", certificate_id=key, certificate_issue=cert["issue"], front_id=m["id"],
             zone=m["zone"], work_day=m["work_day"], shift=m["shift"], work_id=m["work_id"],
             work_revision=m["work_revision"],
             unit=m["unit"], quantity=quantity, record=f"PB-01#{index}", confirmed=True)
        for index, (m, key, quantity) in enumerate(zip(fronts, ("BB50", "BB50", "BB10"), (28, 22, 10)), 2)
    ]
    base = dict(fronts=fronts, certificates=certificates, allocations=allocations)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["allocations"][1]["quantity"] = 23
    for row, qty, ref in zip(revised["allocations"], (29, 21), ("PB-02#2", "PB-02#3")):
        row.update(quantity=qty, record=ref)
    return dict(
        key="BB50", fault="Biên bản BB-50 ghi 50 m² mà bảng chia 28 + 23 = 51 m².",
        request="Xin QA/QC và kỹ sư thi công cung cấp phụ lục phân bổ đúng 50 m² cho hai mũi.",
        change="Phụ lục PB-02 xác nhận lại 29 m² và 21 m², còn chờ 1 + 4 = 5 m².",
        base=(base, {"summary.accepted_m2": 60, "summary.waiting_m2": 5, "summary.held_certificates": 0,
                     "rows.0.outcome": "pass", "data.fronts.0.waiting": 2, "data.fronts.1.waiting": 3}),
        invalid=(invalid, {"summary.accepted_m2": 10, "summary.held_m2": 55, "summary.held_certificates": 1,
                           "rows.0.outcome": "unknown", "rows.0.difference": 1, "rows.1.outcome": "pass",
                           "data.fronts.0.accepted": None}),
        revised=(revised, {"summary.accepted_m2": 60, "summary.waiting_m2": 5, "summary.held_certificates": 0,
                           "rows.0.outcome": "pass", "data.fronts.0.waiting": 1, "data.fronts.1.waiting": 4}),
    )


def _meeting():
    meetings = [dict(id="H01", record="BBH-31", issue="H02", held_on="2026-07-24",
                     chair="Chủ trì họp", confirmed=True)]
    rfis = [dict(id="RF-01", code="RFI-17", status="answered", drawing_id="S-05", drawing_revision="R02",
                 reply_revision="R02", reply_on="2026-07-25", response="PH-17A"),
            dict(id="RF-02", code="RFI-18", status="answered", drawing_id="S-09", drawing_revision="R01",
                 reply_revision="R01", reply_on="2026-07-25", response="PH-18A")]
    common = dict(meeting_id="H01", meeting_issue="H02", rfi_id="RF-01",
                  reviewer="Chủ trì họp", depends_on=[])
    actions = [dict(common, id="CV01", decision_line="01", drawing_id="S-05", drawing_revision="R02",
                    owner="Kỹ sư kết cấu", due_on="2026-07-28"),
               dict(common, id="CV02", decision_line="02", drawing_id=None, drawing_revision=None,
                    owner="Kỹ sư hiện trường", due_on="2026-07-29"),
               dict(common, id="CV03", decision_line="03", drawing_id=None, drawing_revision=None,
                    owner=None, due_on="2026-08-03"),
               dict(common, id="CV04", decision_line="04", rfi_id="RF-02", drawing_id="S-09", drawing_revision="R01",
                    owner="Điều phối hồ sơ", due_on="2026-07-29")]
    handoffs = [dict(id="PC-02", action_id="CV02", from_owner="Kỹ sư hiện trường", to_owner="Chỉ huy mũi B",
                     assigned_on="2026-07-27", due_on=None, record="CH-02#2", confirmed=True)]
    completions = [dict(id=f"XN-{a['id']}", action_id=a["id"], meeting_id=a["meeting_id"],
                        meeting_issue=a["meeting_issue"], decision_line=a["decision_line"], drawing_id=a["drawing_id"],
                        drawing_revision=a["drawing_revision"], completed_on="2026-07-27", recipient=a["owner"],
                        checked_by=a["reviewer"], record="XN-" + a["decision_line"], confirmed=True)
                   for a in (actions[0], actions[3])]
    base = dict(meetings=meetings, rfis=rfis, actions=actions, handoffs=handoffs, completions=completions)
    invalid, revised = deepcopy(base), deepcopy(base)
    invalid["rfis"][0].update(drawing_revision="R03")
    revised["rfis"][0].update(drawing_revision="R03", reply_revision="R03", reply_on="2026-07-29", response="PH-17B")
    revised["actions"][0].update(drawing_revision="R03")
    revised["completions"][0].update(drawing_revision="R03", completed_on="2026-07-30", record="XN-01B")
    return dict(
        key="CV01", fault="S-05 lên R03, việc CV01 vẫn dẫn phản hồi và xác nhận R02.",
        request="Xin chủ trì họp gửi phản hồi RFI-17 và xác nhận hoàn thành CV01 cho đúng S-05 R03.",
        change="PH-17B và XN-01B khớp R03. Phiếu chuyển CV02 sang chỉ huy mũi B vẫn được giữ.",
        base=(base, {"summary.open": 2, "summary.completed": 2, "summary.overdue": 1, "summary.unassigned": 1,
                     "rows.0.outcome": "pass", "rows.1.owner": "Chỉ huy mũi B", "rows.2.state": "unassigned"}),
        invalid=(invalid, {"summary.open": 3, "summary.completed": 1, "rows.0.outcome": "unknown",
                           "rows.1.state": "overdue", "rows.3.outcome": "pass"}),
        revised=(revised, {"summary.open": 2, "rows.0.outcome": "pass", "rows.0.drawing_revision": "R03",
                           "rows.1.recipient_history.0.previous": "Kỹ sư hiện trường", "rows.3.outcome": "pass"}),
    )


def _forecast():
    a = dict(package="GOI-A", wbs="1.1", cost_code="KC", zone="B1", unit="VND", price_basis="Cơ sở trước thuế")
    b = dict(a, package="GOI-B", wbs="2.1", cost_code="MEP", zone="B2")
    stamps = (("K5", "2026-07-24", "R05"), ("K6", "2026-07-31", "R06"))
    forecasts = [
        dict(keys, id=f"{keys['package']}-{period}", period=period, cutoff=stamp, issue=issue,
             actual=actual, remaining=remaining)
        for keys, amounts in ((a, ((6_000_000_000, 4_500_000_000), (6_500_000_000, 4_000_000_000))),
                              (b, ((1_000_000_000, 1_000_000_000), (1_000_000_000, 1_000_000_000))))
        for (period, stamp, issue), (actual, remaining) in zip(stamps, amounts)
    ]
    comparisons = [dict(id=key, before_id=f"{key}-K5", after_id=f"{key}-K6", payment_complete=True)
                   for key in ("GOI-A", "GOI-B")]
    event = dict(a, comparison_id="GOI-A", before_id="GOI-A-K5", after_id="GOI-A-K6",
                 before_issue="R05", after_issue="R06", approved_on="2026-07-28", record_line="01", confirmed=True)
    events = [dict(event, id="CK-01", kind="remaining_to_actual", bucket=None, amount=500_000_000, record="BB-CK")]
    cash = {key: value for key, value in a.items() if key != "price_basis"}
    payments = [dict(cash, id=key, comparison_id="GOI-A", receipt=key, receipt_line="01",
                     amount=amount, paid_on=stamp, confirmed=True)
                for key, amount, stamp in (("CT-05", 200_000_000, "2026-07-24"), ("CT-06", 50_000_000, "2026-07-28"))]
    base = dict(comparisons=comparisons, forecasts=forecasts, events=events, payments=payments)
    invalid = deepcopy(base)
    invalid["forecasts"][1]["remaining"] = 4_200_000_000
    revised = deepcopy(invalid)
    revised["events"].append(dict(event, id="PS-02", kind="increase", bucket="remaining", amount=200_000_000,
                                  record="BB-PS", approved_on="2026-07-30"))
    return dict(
        key="GOI-A", fault="K6 tăng 0,2 tỷ so K5 nhưng mới có chứng từ chuyển nhóm 0,5 tỷ.",
        request="Xin QS và kế toán trưởng xác nhận chứng từ tăng 0,2 tỷ thuộc cùng gói và cơ sở giá.",
        change="Dẫn BB-PS cho 0,2 tỷ dự tính còn lại. Số thực chi trong kỳ vẫn 50 triệu đồng.",
        base=(base, {"rows.0.outcome": "pass", "rows.0.before_forecast_vnd": 10_500_000_000,
                     "rows.0.after_forecast_vnd": 10_500_000_000, "rows.0.reclassified_vnd": 500_000_000,
                     "rows.0.paid_between_vnd": 50_000_000, "summary.net_change_vnd": 0}),
        invalid=(invalid, {"rows.0.outcome": "unknown", "rows.0.unexplained_vnd": 200_000_000,
                           "rows.0.paid_between_vnd": 50_000_000, "rows.1.outcome": "pass",
                           "summary.net_change_vnd": None}),
        revised=(revised, {"rows.0.outcome": "pass", "rows.0.after_forecast_vnd": 10_700_000_000,
                           "rows.0.unexplained_vnd": 0, "rows.0.paid_between_vnd": 50_000_000,
                           "summary.net_change_vnd": 200_000_000}),
    )


def cases():
    return {"R17": _allocation(), "R19": _meeting(), "R20": _forecast()}
