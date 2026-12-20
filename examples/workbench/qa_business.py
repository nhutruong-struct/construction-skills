"""Independent checks for 11 roles in the business, management and operations handoffs."""
from copy import deepcopy

from examples.workbench import commercial, management, operations, pc


def _source(case):
    return case["assets"][case["args"]["source_id"]]


def _versions(original):
    # The common acceptance runner reads these assertions instead of the demo's original "expect".
    return tuple(deepcopy(dict(args=original["args"], assets=original["assets"])) for _ in range(3))


def _summary(**values):
    return {"summary." + key: value for key, value in values.items()}


def _repeat(case, table, index, asset=None):
    duplicate = deepcopy(case)
    doc = duplicate["assets"][asset] if asset else _source(duplicate)
    doc[table].append(deepcopy(doc[table][index]))
    return duplicate


def _spec(tool, key, ask, reviewer, proof, request, fault, change, base, invalid, revised, duplicate,
          *, missing=None, repeated=None):
    return dict(tool=tool, ask=ask, reviewer=reviewer, key=key, proof=proof, request=request,
                missing=missing or base[0]["args"]["source_id"], fault=fault, change=change,
                base=base, invalid=invalid, revised=revised,
                duplicate=(duplicate, repeated if repeated is not None else revised[1].copy()))


def _tender(case):
    base, bad, new = _versions(case)
    _source(bad)["addendum"]["unit"] = "kg"
    _source(new)["addendum"]["quantity"] = 270
    _source(new)["boq"].update(quantity=270, amount_vnd=102600000)
    repeated = deepcopy(new)
    source = _source(repeated)
    # Two competing copies in a single-document slot must not be silently collapsed or summed.
    source["addendum"] = [deepcopy(source["addendum"]) for _ in range(2)]
    return _spec(
        "tender_addendum_review", "PL-02",
        "Đối chiếu phụ lục mời thầu PL-02 với giá dự thầu ống DN100 gói XL-03 và chỉ ra biểu còn sai.",
        "Trưởng phòng đấu thầu",
        "Giá 380.000 đồng/m. Tăng từ 240 lên 265 m cho 25 × 380.000 = 9.500.000 đồng. "
        "Bản sửa tăng 30 m, tổng 270 × 380.000 = 102.600.000 đồng. Đơn vẫn ghi 240 m.",
        "Cho tôi bản trích gói XL-03 gồm PL-02, bảng giá và đơn dự thầu cùng hạn nộp được không?",
        "PL-02 ghi kg trong khi mã BOQ-12 đo theo m. Trả dòng DN100 để đối chiếu đơn vị.",
        "Sửa PL-02 lên 270 m và cập nhật bảng khối lượng. Hai bản phụ lục cùng đặt vào ô một tài liệu phải giữ chờ.",
        (base, _summary(new_quantity=265, difference_vnd=9500000, revised_vnd=100700000, mismatched_forms=1)),
        (bad, dict(_summary(new_quantity=None, revised_vnd=None), **{"rows.0.subject": "PL-02", "rows.0.outcome": "fail"})),
        (new, _summary(new_quantity=270, difference_vnd=11400000, revised_vnd=102600000, mismatched_forms=1)),
        repeated, repeated={"summary.revised_vnd": None, "rows.0.rule": "addendum", "rows.0.outcome": "unknown"})


def _procurement(case):
    base, bad, new = _versions(case)
    _source(bad)["deliveries"][0]["spec"] = "Ống thép DN100 SCH80"
    _source(new)["deliveries"][0].update(arrival="2026-07-31", revision="R03")
    return _spec(
        "procurement_delivery_review", "PO-77/D1",
        "Đợt PO-77/D1 về khi nào, tầng 8 cần mua thêm bao nhiêu mét ống DN100 và giá giao đến là bao nhiêu?",
        "Thủ kho và trưởng mua hàng",
        "1.000 − 180 − (250 − 30) = 600 m. Sau đổi ngày, cần 820 m. Lấy tròn 137 kiện × 6 = 822 m. "
        "B gồm cước, 822 × 43.000 = 35.346.000 đồng.",
        "Cho tôi bảng nhu cầu tầng 8 kèm tồn đã kiểm, lịch giao PO-77 và hai báo giá được không?",
        "PO-77/D1 ghi SCH80 khác SCH40. Trả mua hàng rà đúng dòng vật tư trước khi trừ hàng về.",
        "Dời PO-77/D1 sang 31/07, sau ngày cần 30/07. Lặp đợt này chỉ tính một lần vào hàng muộn.",
        (base, _summary(required=600, on_time=220, late=100, lowest_vnd=25800000)),
        (bad, {"summary.required": None, "summary.available": 180, "rows.1.subject": "PO-77/D1",
               "rows.1.outcome": "fail"}),
        (new, _summary(required=820, on_time=0, late=320, lowest_vnd=35346000)),
        _repeat(new, "deliveries", 0))


def _qs(case):
    base, bad, new = _versions(case)
    _source(bad)["records"][1]["unit"] = "m2"
    _source(new)["records"][1].update(quantity=5, revision="R03")
    _source(new)["current"].update(cumulative=55, revision="R03")
    return _spec(
        "qs_period_review", "BB-14",
        "Chốt khối lượng nghiệm thu kỳ K5 cho sàn BT-S04 theo BB-11, BB-14 và lũy kế kỳ trước.",
        "Trưởng QS và QA/QC",
        "Thiết kế (420 − 20) × 0,15 = 60 m³. K5 có 56 − 40 = 16 m³. "
        "Sau sửa, BB-11 và BB-14 có 10 + 5 = 15 m³, còn 60 − 55 = 5 m³ cần xác minh.",
        "Cho tôi bộ đối chiếu BT-S04 kèm quy tắc đo, hai biên bản và lũy kế K4, K5 được không?",
        "BB-14 dùng m² thay cho m³. Trả QA/QC kiểm đơn vị, giữ riêng khối lượng thiết kế.",
        "BB-14 sửa từ 6 còn 5 m³, lũy kế K5 còn 55 m³. Lặp BB-14 không tăng số biên bản.",
        (base, _summary(design=60, accepted=16, design_difference=4, records=2)),
        (bad, {"summary.accepted": None, "summary.design": 60, "rows.2.subject": "BB-14", "rows.2.outcome": "fail"}),
        (new, _summary(design=60, accepted=15, design_difference=5, records=2)),
        _repeat(new, "records", 1))


def _contract(case):
    base, bad, new = _versions(case)
    _source(bad)["receipts"][0]["contract"] = "HD-16"
    _source(new)["receipts"][0].update(amount_vnd=230000000, revision="R03")
    return _spec(
        "contract_period_review", "PT-05",
        "So đề nghị thanh toán kỳ K5 của HD-15 với thực nhận theo PT-05 và tách phát sinh chờ duyệt.",
        "Trưởng bộ phận hợp đồng và kế toán trưởng",
        "Đề nghị trước thuế bằng 2.400 − 1.900 − 60 − 25 = 415 triệu đồng. "
        "PT-05 ghi thực nhận 200 rồi 230 triệu đồng. Phát sinh chờ 80 triệu đồng vẫn nằm ngoài lũy kế.",
        "Cho tôi bản trích HD-15 gồm bảng QS, xác nhận hai kỳ, giảm trừ và PT-05 được không?",
        "PT-05 dẫn HD-16 khác hợp đồng đang rà. Trả kế toán xác minh phiếu, chưa ghi số thực nhận.",
        "Đối chiếu bản sửa PT-05 tăng thực nhận lên 230 triệu đồng. Giữ số đề nghị và khoản chờ.",
        (base, _summary(proposal_vnd=415000000, received_vnd=200000000, pending_vnd=80000000)),
        (bad, _summary(proposal_vnd=415000000, received_vnd=None, pending_vnd=80000000)),
        (new, _summary(proposal_vnd=415000000, received_vnd=230000000, pending_vnd=80000000)),
        _repeat(new, "receipts", 0))


def _advance(case):
    base, bad, new = _versions(case)
    _source(bad)["vouchers"][1]["project"] = "DEMO-OTHER"
    _source(new)["vouchers"][1].update(amount_vnd=20000000, revision="R03")
    _source(new)["receivable"].update(balance_vnd=6000000, revision="R03")
    return _spec(
        "site_advance_review", "HD-08",
        "Rà tạm ứng TU-08, chứng từ chi HD-08 và số chưa giải trình trong kỳ K5.",
        "Thủ quỹ và kế toán trưởng",
        "Dư ban đầu 30 − 21 − 4 = 5 triệu đồng. Sửa khoản đã duyệt còn 20 triệu đồng thì dư 6 triệu, "
        "trong đó 3 triệu chờ và 3 triệu chưa giải trình.",
        "Cho tôi sổ TU-08 cùng chứng từ đã duyệt, tiền nộp lại và đối chiếu công nợ được không?",
        "HD-08 ghi công trình khác. Trả người lập kiểm mã công trình theo phiếu và hóa đơn trước khi giảm dư.",
        "HD-08 sửa chi đã duyệt còn 20 triệu đồng, đối chiếu công nợ 6 triệu đồng. Lặp phiếu không trừ thêm.",
        (base, _summary(balance_vnd=5000000, approved_vnd=21000000, pending_vnd=3000000, unexplained_vnd=2000000)),
        (bad, _summary(balance_vnd=None, approved_vnd=None)),
        (new, _summary(balance_vnd=6000000, approved_vnd=20000000, pending_vnd=3000000, unexplained_vnd=3000000)),
        _repeat(new, "vouchers", 1))


def _site(case):
    base, bad, new = _versions(case)
    _source(bad)["handovers"][1]["crew_id"] = "TO-3"
    _source(new)["slots"][1].update(start="2026-07-24T10:00:00+07:00", revision="R03")
    return _spec(
        "site_shift_review", "CA-2",
        "Lập phiếu giao ban ca sáng tầng 5, rà đăng ký CA-2 và xung đột mặt bằng giữa hai tổ ở khu B.",
        "Chỉ huy trưởng và kỹ sư hiện trường",
        "Hai khoảng 7–10 giờ và 9–11 giờ trùng 1 giờ. Khi tổ 2 bắt đầu lúc 10 giờ, "
        "hai khoảng chỉ tiếp giáp. Tổ 1 vẫn thiếu xác nhận, tổ 2 và tổ 3 có thể trình xem xét riêng.",
        "Cho tôi bộ đăng ký ca S1 tầng 5 cùng phiếu giao mặt bằng và nhật ký từng tổ được không?",
        "Phiếu bàn giao CA-2 ghi TO-3, đăng ký ghi TO-2. Trả kỹ sư rà lại người nhận và mã tổ.",
        "Bản lịch sửa ghi tổ 2 bắt đầu lúc 10 giờ. Nhập lặp CA-2 không tạo thêm xung đột.",
        (base, _summary(conflicts=1, missing_handovers=1, independent=1)),
        (bad, _summary(conflicts=1, missing_handovers=2, independent=1)),
        (new, _summary(conflicts=0, missing_handovers=1, independent=2)),
        _repeat(new, "slots", 1))


def _progress(case):
    base, bad, new = _versions(case)
    bad["assets"]["pc-diary"]["rows"][4]["Unit"] = "m³"
    new["assets"]["pc-diary"]["rows"][4].update(Gross=140, Revision="B")
    return _spec(
        "progress_quantity_track", "T24",
        "Theo dõi khối lượng xây tường khu B tuần 30, so phiếu T24 với kế hoạch và phần chờ nghiệm thu.",
        "Kỹ sư tiến độ và kỹ sư hiện trường",
        "Năm ca kế hoạch 5 × 130 = 650 m², báo 5 × 120 = 600 m², nghiệm thu 5 × 108 = 540 m². "
        "T24 tăng 20 m² thì thực hiện 620, thiếu 30 và chờ nghiệm thu 80 m².",
        "Cho tôi nhật ký sản lượng các ca từ 20 đến 24/07 của W01 khu B được không?",
        "Phiếu T24 ghi m³, BOQ W01 ghi m². Trả kỹ sư hiện trường rà đơn vị ca cuối, chưa cộng đủ tuần.",
        "T24 bản B ghi 140 m², không có phần làm lại. Nhập lại cùng T24 chỉ cộng một lần.",
        (base, _summary(planned=650, actual=600, accepted=540, shortfall=50, pending=60)),
        (bad, {"summary.actual": None, "summary.planned": 650, "rows.0.rule": "unknown_work",
               "rows.0.source_row": 5}),
        (new, _summary(planned=650, actual=620, accepted=540, shortfall=30, pending=80)),
        _repeat(new, "rows", 4, "pc-diary"), missing="pc-diary")


def _rfi(case):
    base, bad, new = _versions(case)
    _source(bad)["responses"][0]["transmittal"] = "PC-03"
    responses = _source(new)["responses"]
    responses.append(dict(responses[0], ref="PH-03", revision="R03", date="2026-07-24",
                          issue_revision="R03", transmittal="PC-03", answer="Đã rà cao độ theo KT-01 R03."))
    return _spec(
        "rfi_revision_review", "RFI-17",
        "Rà phản hồi RFI-17 theo từng lần phát hành và phiếu chuyển, cho tôi biết bản nào còn mở.",
        "Chủ trì thiết kế và trưởng nhóm điều phối",
        "Hai lần phát hành, ban đầu chỉ R02 có phản hồi cùng mã. Bổ sung PH-03 đúng PC-03 thì "
        "cả hai bản có phản hồi. Hạn bản R03 vẫn chưa có căn cứ.",
        "Cho tôi sổ RFI-17 kèm phiếu chuyển, phản hồi và biên bản họp theo từng bản được không?",
        "PH-02 của RFI-17 bản R02 dẫn PC-03 của R03. Trả điều phối đối chiếu phiếu chuyển gốc.",
        "Bổ sung phản hồi PH-03 đã xác nhận đúng R03 và PC-03. Bản sao PH-03 không tạo thêm lần phát hành.",
        (base, _summary(revisions=2, answered=1, open_items=1)),
        (bad, _summary(revisions=2, answered=0, open_items=2)),
        (new, {"summary.revisions": 2, "summary.answered": 2, "summary.open_items": 0,
               "data.register.1.response_ref": "PH-03", "data.register.1.due": None}),
        _repeat(new, "responses", 1))


def _forecast(case):
    base, bad, new = _versions(case)
    _source(bad)["remaining"][1]["package"] = "GOI-B"
    _source(new)["remaining"][1].update(amount_vnd=3800000000, revision="R03")
    return _spec(
        "project_forecast_review", "CL-2",
        "Cập nhật dự báo chi phí gói A theo CL-2 và tách kịch bản có phát sinh chưa duyệt.",
        "Giám đốc dự án, QS và kế toán trưởng",
        "Thực tế 6 tỷ đồng, phần còn lại 0,5 + 4 = 4,5 tỷ đồng. Sau sửa, cơ sở 6 + 0,5 + 3,8 = 10,3 tỷ đồng, "
        "vượt ngân sách 0,3 tỷ đồng. Kịch bản thêm 0,3 tỷ đồng thành 10,6 tỷ đồng.",
        "Cho tôi bảng dự báo gói A kỳ K5 có ngân sách, chi phí thực tế, cam kết và phần còn lại được không?",
        "CL-2 mang mã GOI-B khác gói A. Trả QS rà mã gói, giữ phần thực tế đã đối chiếu riêng.",
        "CL-2 bản R03 ghi phần còn lại 3,8 tỷ đồng. Cam kết PO-01 đã nằm trong cơ sở.",
        (base, _summary(actual_vnd=6000000000, forecast_vnd=10500000000, variance_vnd=500000000, scenario_vnd=10800000000)),
        (bad, _summary(actual_vnd=6000000000, forecast_vnd=None, scenario_vnd=None)),
        (new, _summary(actual_vnd=6000000000, forecast_vnd=10300000000, variance_vnd=300000000, scenario_vnd=10600000000)),
        _repeat(new, "remaining", 1))


def _permit(case):
    base, bad, new = _versions(case)
    _source(bad)["drawing"][0]["unit"] = "m"
    doc = _source(new)
    doc["drawing"][0].update(value=4820, revision="R04")
    doc["requirements"][0]["drawing_revision"] = "R04"
    for table, ref in (("requests", "YC-04"), ("receipts", "BN-04")):
        doc[table][0].update(ref=ref, revision="R04", issue_revision="R04", transmittal="PC-04", receipt_id="BN-04")
    return _spec(
        "permit_dossier_review", "KT-01",
        "Rà hồ sơ giấy phép khối A, so diện tích trên đơn với bảng chỉ tiêu và tờ KT-01.",
        "Phụ trách pháp chế và chủ trì kiến trúc",
        "KT-01 R03 ghi 4.880 m², đơn và bảng chỉ tiêu cùng 4.820 m², lệch 60 m². "
        "KT-01 R04 còn 4.820 m², chênh bằng 0. Vẫn chờ phản hồi đúng bản.",
        "Cho tôi bộ hồ sơ khối A gồm đơn, bảng chỉ tiêu, KT-01 và phiếu yêu cầu bổ sung được không?",
        "KT-01 ghi m thay cho m². Trả chủ trì kiến trúc rà chỉ tiêu và cách đo, chưa nêu chênh diện tích.",
        "Nhận KT-01 R04 cùng phiếu chuyển PC-04 và biên nhận BN-04. Lặp tờ cùng bản không tăng số chỉ tiêu.",
        (base, {"summary.indicators": 1, "summary.discrepancies": 1, "data.comparisons.0.delta": 60}),
        (bad, {"summary.open_items": 1, "data.comparisons.0.delta": None, "data.comparisons.0.drawing_unit": "m"}),
        (new, {"summary.indicators": 1, "summary.discrepancies": 0, "summary.open_items": 1,
               "data.comparisons.0.delta": 0, "data.comparisons.0.response_matched": False}),
        _repeat(new, "drawing", 0))


def _fm(case):
    base, bad, new = _versions(case)
    _source(bad)["orders"][9]["serial"] = "SN-011"
    _source(new)["evidence"][9].update(done_on="2026-07-19", revision="R03")
    return _spec(
        "fm_workorder_review", "WO-10",
        "Kiểm phiếu bảo trì WO-10, tỷ lệ hoàn tất đúng hạn tháng 7 và các việc quá hạn cần chuyển ca.",
        "Trưởng kỹ thuật vận hành",
        "Có 12 phiếu đến hạn, 9 đúng hạn nên đạt 75%. BB-10 sửa ngày hoàn tất từ 20/07 về đúng hạn 19/07, "
        "tỷ lệ thành 10/12 = 83,33%. Vẫn có hai phiếu mở quá hạn.",
        "Cho tôi sổ bảo trì tháng 7 kèm danh mục tài sản, lịch hẹn và biên bản hoàn tất được không?",
        "WO-10 ghi sê-ri SN-011 trong khi AS-010 mang SN-010. Trả trưởng ca rà thẻ máy và hồ sơ bàn giao.",
        "Nhận BB-10 R03 ghi hoàn tất 19/07. Nhập lặp biên bản vẫn tính một phiếu đúng hạn.",
        (base, _summary(due=12, on_time=9, on_time_pct=75, late=1, open_overdue=2)),
        (bad, {"summary.held_orders": 1, "summary.on_time_pct": None, "data.register.9.state": "hold"}),
        (new, _summary(due=12, on_time=10, on_time_pct=83.33, late=0, open_overdue=2)),
        _repeat(new, "evidence", 9))


def cases():
    money, managers = commercial.cases(), management.cases()
    return {
        "vn-tender-engineer": _tender(money["tender_addendum_review"]),
        "vn-procurement": _procurement(money["procurement_delivery_review"]),
        "vn-quantity-surveyor": _qs(money["qs_period_review"]),
        "vn-contract-claims": _contract(money["contract_period_review"]),
        "vn-site-accountant": _advance(money["site_advance_review"]),
        "vn-site-manager": _site(managers["site_shift_review"]),
        "vn-planning-engineer": _progress(pc.cases()["progress_quantity_track"]),
        "vn-project-coordinator": _rfi(managers["rfi_revision_review"]),
        "vn-project-manager": _forecast(managers["project_forecast_review"]),
        "vn-permit-specialist": _permit(operations.permit_case()),
        "vn-facility-manager": _fm(operations.fm_case()),
    }
