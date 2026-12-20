"""Independent role-level expectations for survey, design, BIM and shop drawings."""
from copy import deepcopy

from examples.workbench import coordination, csi, delivery, design, packages


def _versions(case):
    return tuple(deepcopy(dict(args=case["args"], assets=case["assets"])) for _ in range(3))


def _rows(case, field):
    return case["assets"][case["args"][field + "_id"]]["rows"]


def _repeat(case, source, index, field="rows"):
    repeated = deepcopy(case)
    values = repeated["assets"][source]
    if field:
        values = values[field]
    values.append(deepcopy(values[index]))
    return repeated


def _at(index, subject, outcome, fields=None, **summary):
    values = dict(subject=subject, outcome=outcome, **(fields or {}))
    return {**{"summary." + k: v for k, v in summary.items()},
            **{f"rows.{index}." + k: v for k, v in values.items()}}


def _spec(tool, key, ask, reviewer, proof, missing, request, fault, change, base, invalid, revised, duplicate):
    return dict(tool=tool, key=key, ask=ask, reviewer=reviewer, proof=proof, missing=missing, request=request,
                fault=fault, change=change, base=base, invalid=invalid, revised=revised, duplicate=duplicate)


def _survey(case):
    base, bad, new = _versions(case)
    _rows(bad, "observed")[3]["zone"] = "Sân đông"
    _rows(new, "observed")[3]["z"] = "30.007"
    return _spec(
        "survey_point_compare", "P04", "Kiểm cao độ P04 và các mốc hai đợt khảo sát trước khi giao nền thiết kế.",
        "Chủ nhiệm khảo sát",
        "P04 lệch (30,012 − 30,000) × 1.000 = +12 mm, vượt 10 mm. Đo lại còn +7 mm. "
        "Bốn điểm đợt D1 trong giới hạn sau sửa, P05 đợt D2 vẫn thiếu hệ cao độ.",
        "sd-ks-observed", "Cho tôi sổ đo thực tế hai đợt D1 và D2 có ghi khu vực và hệ cao độ được không?",
        "P04 thuộc sân tây nhưng sổ đo ghi sân đông. Trả tổ đo đối chiếu vị trí trước khi tính chênh cao.",
        "P04 đo lại được 30,007 m. Nếu trùng dòng P04 thì giữ cả hai để kiểm, không công nhận hai điểm đạt.",
        (base, _at(3, "P04", "fail", dict(dz_mm=12), matched=3, differences=1, unresolved=1)),
        (bad, _at(3, "P04", "unknown", dict(dz_mm=None), matched=3, unresolved=2)),
        (new, _at(3, "P04", "pass", dict(dz_mm=7), matched=4, blocked_surveys=1)),
        (_repeat(new, "sd-ks-observed", 3), _at(3, "P04", "unknown", dict(dz_mm=None), matched=3)))


def _built():
    base, bad, new = _versions(design.as_built_case())
    _rows(bad, "observed")[0]["unit"] = "cm"
    _rows(new, "observed")[0]["x"] = 1006
    return _spec(
        "survey_point_compare", "P7", "So tọa độ hoàn công P7 và P8 với thiết kế, ghi sai lệch từng trục bằng mm.",
        "Tổ trưởng trắc đạc và kỹ sư thi công",
        "P7 có 1.003 − 1.000 = +3, 1.998 − 2.000 = −2, 3.001 − 3.000 = +1 mm. "
        "Đo lại X lệch +6 mm, vượt giới hạn 5 mm. P8 thiếu số đo nên không tính.",
        "sd-hc-control", "Cho tôi bảng tọa độ thiết kế P7 và P8 cùng mốc gốc của đợt hoàn công HC được không?",
        "P7 ghi cm ngoài quy ước m hoặc mm. Trả tổ trắc đạc kiểm đơn vị gốc trước khi so XYZ.",
        "Thay X thực đo P7 bằng 1.006 mm. Khi nhập trùng số đo phải giữ chờ và không đếm hai lần vượt giới hạn.",
        (base, _at(0, "P7", "pass", dict(dx_mm=3, dy_mm=-2, dz_mm=1), matched=1, unresolved=1)),
        (bad, _at(0, "P7", "unknown", dict(dx_mm=None), blocked_surveys=1, matched=0)),
        (new, _at(0, "P7", "fail", dict(dx_mm=6, dy_mm=-2, dz_mm=1), differences=1, unresolved=1)),
        (_repeat(new, "sd-hc-observed", 0), _at(0, "P7", "unknown", dict(dx_mm=None), differences=0)))


def _geo(case):
    base, bad, new = _versions(case)
    _rows(bad, "lab_reports")[2]["unit"] = "kPa"
    for row in _rows(new, "usage"):
        if row["sample_id"] == "M02":
            row.update(report_id="TN2B", issue="B", value="19.5")
    return _spec(
        "geo_sample_trace", "M02", "Truy mẫu M02 từ hố khoan đến phiếu thay thế và tìm bảng chỉ tiêu phải sửa.",
        "Phòng thí nghiệm và chủ trì địa kỹ thuật",
        "M02 tại HK-01 sâu 2–3 m có w tăng 19,5 − 18 = 1,5 điểm phần trăm. Cập nhật B01 và B03 "
        "thì 4 bảng chờ giảm còn 2 do M07 vẫn trùng ở HK-02 và HK-03.",
        "sd-lab-reports", "Cho tôi bản trích phiếu thí nghiệm có cả TN2 và TN2B cùng đơn vị và phương pháp được không?",
        "TN2B của M02 ghi kPa trong khi TN2 dùng %. Trả phòng thí nghiệm xác nhận đơn vị chỉ tiêu w.",
        "B01 và B03 đổi sang TN2B với 19,5 %. Nếu TN2B lặp thì chưa xác định được phiếu hiện hành.",
        (base, _at(1, "M02", "warning", dict(delta=1.5, affected_tables="B01, B03"), affected_tables=4)),
        (bad, _at(1, "M02", "unknown", dict(delta=None, unit="kPa"), matched=3, changed_results=0)),
        (new, _at(1, "M02", "pass", dict(delta=1.5), affected_tables=2, duplicate_codes=1, matched=4)),
        (_repeat(new, "sd-lab-reports", 2), _at(1, "M02", "unknown", dict(delta=None), changed_results=0)))


def _rooms(case):
    base, bad, new = _versions(case)
    _rows(bad, "plans")[0]["issue"] = "B"
    _rows(new, "room_schedule").pop(2)
    return _spec(
        "design_room_reconcile", "P301", "Rà phiếu tách phòng P301 tầng 3, so diện tích và mã còn sót trên bảng phòng.",
        "Chủ trì kiến trúc",
        "P301A và P301B có 12 + 18 = 30 m², bằng P301 cũ. Bảng B đang có cả 3 mã. Bỏ mã cũ còn 2 phòng.",
        "sd-room-schedule", "Cho tôi bảng phòng tầng 3 bản B sau phiếu tách PC01 được không?",
        "Mặt bằng trước tách ghi P301 bản B trong khi PC01 chỉ bản A. Trả kiến trúc kiểm đúng lần phát hành.",
        "Bỏ mã P301 cũ trên bảng B. Nếu P301A bị lặp thì tạm dừng đối chiếu tổng diện tích tách phòng.",
        (base, _at(0, "P301", "pass", dict(ticket="PC01"), delta_m2=0, stale_codes=1, differences=1)),
        (bad, _at(0, "P301", "unknown", dict(ticket="PC01", delta_m2=None), changes=0, unresolved=1)),
        (new, _at(0, "P301", "pass", dict(ticket="PC01"), delta_m2=0, stale_codes=0, differences=0)),
        (_repeat(new, "sd-room-schedule", 0), _at(0, "P301", "unknown", dict(delta_m2=None), changes=0, matched=0)))


def _finishes(case):
    base, bad, new = _versions(case)
    _rows(bad, "approvals")[3]["issue"] = "A"
    _rows(new, "approvals")[3]["material"] = "VL07"
    return _spec(
        "design_finish_reconcile", "V01", "So vật liệu vách V01 phòng P301A trên tờ nội thất I-307 và phiếu mẫu.",
        "Chủ trì nội thất và mua sắm",
        "Trần T01 có 70 m². Vách 8 m² chỉ ghép được khi VL07 trên tờ và phiếu khớp nhau, tổng 78 m². "
        "T02 hết hiệu lực và T03 chưa đo vẫn giữ riêng.",
        "sd-approvals", "Cho tôi sổ phiếu mẫu phòng P301A có PD-V01 cùng ngày hiệu lực được không?",
        "PD-V01 ghi bản A khác tờ I-307 bản B. Trả nhóm nội thất kiểm lại đúng phiếu trước khi so vật liệu.",
        "Thay bản trích PD-V01 ghi VL09 bằng bản đã xác minh VL07. Phiếu trùng giữ lại 8 m² để kiểm.",
        (base, _at(3, "V01", "fail", dict(approved="VL09", drawn="VL07"), ready_m2=70, on_hold=3)),
        (bad, _at(3, "V01", "unknown", dict(approval="PD-V01"), ready_m2=70, unresolved=3)),
        (new, _at(3, "V01", "pass", dict(approved="VL07", measured=8), ready_m2=78, on_hold=2)),
        (_repeat(new, "sd-approvals", 3), _at(3, "V01", "unknown", ready_m2=70, on_hold=3)))


def _landscape(case):
    base, bad, new = _versions(case)
    _rows(bad, "grading")[4].update(utility_state="clear", quantity_unit="m²")
    _rows(new, "grading")[4]["utility_state"] = "clear"
    return _spec(
        "landscape_interface_review", "CT05", "Kiểm hố trồng CT05 với tuyến ngầm và đếm số cây đủ căn cứ giao QS.",
        "Chủ trì cảnh quan và hạ tầng",
        "16 hố mỗi hố 1 cây, giữ CT05 và CT06 còn 14 cây. Xác minh CT05 thì 14 + 1 = 15 cây.",
        "sd-tree-grading", "Cho tôi bản trích LC-02 có số cây từng hố và xác nhận tuyến ngầm HT-01 được không?",
        "Dòng CT05 đã rõ tuyến ngầm nhưng ghi m² cho cây. Trả cảnh quan kiểm đơn vị trước khi cộng.",
        "Cập nhật xác nhận không vướng tuyến ngầm cho CT05. Nếu trùng CT05 chỉ giữ 14 cây độc lập.",
        (base, _at(4, "CT05", "unknown", trees=14, unresolved=2)),
        (bad, _at(4, "CT05", "unknown", dict(quantity_unit="m²"), trees=14, area_m2=0)),
        (new, _at(4, "CT05", "pass", trees=15, unresolved=1)),
        (_repeat(new, "sd-tree-grading", 4), _at(4, "CT05", "unknown", trees=14, unresolved=2)))


def _structure():
    tool = "structural_revision_reconcile"
    base, bad, new = _versions(csi.cases()[tool])
    bad["assets"]["received-01"][3]["unit"] = "kPa"
    new["assets"]["received-01"][3]["value"] = 435
    return _spec(
        tool, "C04", "So phản lực chân cột C04 tổ hợp U01 bản ETABS K04 với bảng nhận của nhóm móng.",
        "Chủ trì kết cấu và người kiểm độc lập",
        "435.000 N chia 1.000 = 435 kN trên trục Global, cùng dấu Fz. Bảng nhận ghi 450 − 435 = +15 kN. "
        "Sửa C04 về 435 kN thì cả 4 dòng khớp. Phép đối chiếu chưa xác nhận an toàn kết cấu.",
        "received-01", "Cho tôi bảng nhận phản lực tại chân cột gồm C04, Fz, đơn vị và tổ hợp U01 bản K04 được không?",
        "Bảng nhận C04 ghi kPa cho lực Fz. Trả nhóm móng xác minh đơn vị lực, giữ ba cột độc lập.",
        "Cập nhật C04 thành 435 kN. Khi lặp dòng C04 phải dừng ghép cột đó để phân biệt chứng từ.",
        (base, _at(3, "C04", "fail", dict(normalized_source=435, delta=15), matched=3, differences=1)),
        (bad, _at(3, "C04", "unknown", dict(target_unit="kPa", delta=None), matched=3, unresolved=1)),
        (new, _at(3, "C04", "pass", dict(delta=0), matched=4, differences=0)),
        (_repeat(new, "received-01", 3, None), _at(3, "C04", "unknown", matched=3, differences=0)))


def _mep():
    base, bad, new = _versions(coordination.mep_case())
    _rows(bad, "schedule")[0]["unit"] = "V"
    _rows(new, "schematic")[0].update(value=11, issue="B", manufacturer="H2")
    return _spec(
        "mep_connection_reconcile", "P01", "Đối chiếu đầu cấp điện P01 của AHU-03 sau đổi hãng và liệt kê tờ cần sửa.",
        "Chủ trì điện và chủ trì cơ điện",
        "Hai tờ cũ gồm E-01 ghi 9 thay vì 11 kW và P-01 ghi 25 thay vì 32 mm. Sửa điện xong còn 1 trong 5 "
        "điểm chờ, riêng P01 có 11 − 11 = 0 kW.",
        "dc-ahu-schedule", "Cho tôi bảng máy AHU-03 bản B có thông số hãng, mã đầu nối và đơn vị được không?",
        "Dòng P01 dùng V cho công suất. Trả bộ môn điện đối chiếu đơn vị trên CAT-2 trước khi so với E-01.",
        "Thay dòng P01 trên E-01 bằng bản B ghi 11 kW hãng H2. Khi lặp dòng này chỉ giữ một việc kiểm P01.",
        (base, _at(3, "P01", "unknown", dict(sheet="E-01", sheet_issue="A"), matched=3, open_items=2)),
        (bad, _at(3, "P01", "unknown", dict(schedule_unit="V", schedule_delta=None), matched=3, open_items=2)),
        (new, _at(3, "P01", "pass", dict(sheet_issue="B", schedule_delta=0), matched=4, open_items=1)),
        (_repeat(new, "dc-ahu-schematic", 0), _at(3, "P01", "unknown", matched=3, open_items=2)))


def _model():
    base, bad, new = _versions(coordination.change_case())
    _rows(bad, "after")[0]["unit"] = "m"
    _rows(new, "ticket")[0]["value"] = 980
    return _spec(
        "revit_change_reconcile", "D01", "Rà phiếu A17 thay chiều rộng cửa D01 và hai cửa cùng nhóm, kiểm cả ngoài phạm vi.",
        "Trưởng nhóm dựng hình BIM",
        "18 cửa trừ 3 đích còn 15 cửa giữ nguyên. D01 từ 900 lên 950 mm đúng phiếu đầu. "
        "Phiếu sửa lên 980 mm thì bản trích còn thiếu 980 − 950 = 30 mm, riêng 17 cửa còn lại khớp.",
        "dc-door-after", "Cho tôi bản trích RVT-B sau sửa ở lần B có đủ 18 cửa và cấp gán tham số Width được không?",
        "Tọa độ D01 sau sửa ghi m trong khi hai bản cần cùng mm. Trả nhóm dựng hình kiểm nguồn xuất.",
        "Thay chỉ tiêu D01 trong phiếu A17 thành 980 mm. Nếu có hai dòng phiếu cho một đích thì dừng xác nhận.",
        (base, _at(0, "D01", "pass", dict(after=950, requested=950), target_changed=3, outside_unchanged=15, verified=True)),
        (bad, _at(0, "D01", "unknown", complete=False, matched=17, verified=False)),
        (new, _at(0, "D01", "fail", dict(after=950, requested=980), matched=17, differences=1, verified=False)),
        (_repeat(new, "dc-door-ticket", 0), _at(0, "D01", "unknown", complete=False, differences=0, verified=False)))


def _federation():
    case = coordination.federation_case()
    # Independent control report received before the model. Do not treat it as the missing model.
    controls = _rows(coordination.federation_case(offset=True), "control")
    controls[-1]["x"] = 140
    _rows(case, "control").extend(row for row in controls if row["model_id"] == "MEP")
    base, bad, new = _versions(case)
    _rows(bad, "manifest")[2].update(present=True, revision="A")
    _rows(new, "manifest")[2].update(present=True, revision="B")
    return _spec(
        "bim_federation_preflight", "MEP", "Kiểm mô hình ống MEP và phạm vi lượt phối hợp T-01 trước khi rà tám vấn đề BCF.",
        "Điều phối BIM và chủ trì cơ điện",
        "Thiếu MEP nên chỉ 2 trong 3 mô hình đủ căn cứ. Khi đủ bản B, 3 mô hình × 3 mốc = 9 điểm khớp. "
        "Một cặp đủ nguồn để rà lại 8 vấn đề, số va chạm 0 chưa phải xác nhận đóng.",
        "dc-pipes-manifest", "Cho tôi danh mục mô hình phối hợp kèm bản dự kiến và bản đã nhận cho MEP được không?",
        "MEP có bản A trong khi danh mục yêu cầu B. Trả chủ trì cơ điện kiểm đúng phiên bản của lượt T-01.",
        "Bổ sung xác nhận đã nhận MEP bản B. Lặp MEP trong danh mục thì giữ lại đúng tám vấn đề ban đầu.",
        (base, _at(3, "MEP", "unknown", missing_models=1, models_ready=2, issues_on_hold=8)),
        (bad, _at(3, "MEP", "unknown", missing_models=0, models_ready=2, pairs_ready=0, issues_on_hold=8)),
        (new, _at(3, "MEP", "pass", dict(revision="B"), models_ready=3, pairs_ready=1, issues_for_review=8)),
        (_repeat(new, "dc-pipes-manifest", 2), _at(3, "MEP", "unknown", models_ready=2, issues_on_hold=8)))


def _manager():
    case = delivery.delivery_case()
    # A delivery can precede the matching task-team plan. Keep this receipt unchanged across all variants.
    assets = case["assets"]
    package = assets["dl-expected"]["packages"][2]
    contacts = {k: package[k] for k in ("discipline", "loin", "owner")}
    receipt = {k: package[k] for k in ("package_id", "filename", "revision", "format", "unit")}
    assets["dl-manifest"]["rows"].append(dict(contacts, filename=receipt["filename"], revision="R2",
                                              state="Shared", suitability="S1"))
    assets["dl-matrix"]["rows"].append(contacts)
    assets["dl-evidence"]["received"].append(dict(receipt, received_on="2026-07-22"))
    assets["dl-evidence"]["checks"].append(dict(receipt, record_id="BB-P03", reviewer="CHECK-MEP",
                                               locator="Dòng 1", checked_on="2026-07-23", outcome="pass"))
    base, bad, new = _versions(case)
    bad["assets"]["dl-expected"]["packages"][2]["filename"] = "DEMO-MEP-003.rvt"
    plan = new["assets"]["dl-expected"]
    plan["packages"][2]["approver"] = "BIM-manager"
    plan["team_plan"].append(dict(plan["packages"][2], source="TIDP-MEP", confirmed=True))
    return _spec(
        "cde_check_delivery", "P03", "Rà gói giao nộp P03 ở mốc M2 theo kế hoạch tổng, kế hoạch nhóm và biên bản kiểm.",
        "Quản lý BIM và PM",
        "Có 3 biên nhận nhưng chỉ 2 gói có kế hoạch nhóm. P03 thiếu người duyệt và dòng nhóm. "
        "Bổ sung cả hai thì 3 gói đủ căn cứ trình kiểm, chưa phát hành.",
        "dl-expected", "Cho tôi bản trích kế hoạch tổng và kế hoạch từng nhóm tại mốc M2 được không?",
        "Tên P03 có đuôi .rvt khác IFC4 dự kiến và biên nhận .ifc. Trả trưởng bộ môn kiểm tên tệp.",
        "Bổ sung đầu mối duyệt P03 và dòng TIDP-MEP. Hai dòng trùng P03 khiến gói này phải kiểm lại.",
        (base, _at(2, "P03", "unknown", dict(record="BB-P03"), expected=3, ready=2, unassigned=1)),
        (bad, _at(2, "P03", "fail", dict(expected_file="DEMO-MEP-003.rvt"), ready=2, pending=1)),
        (new, _at(2, "P03", "pass", dict(approver="BIM-manager"), ready=3, unassigned=0, pending=0)),
        (_repeat(new, "dl-expected", 2, "team_plan"), _at(2, "P03", "unknown", expected=3, ready=2, pending=1)))


def _specialist(case):
    base, bad, new = _versions(case)
    key = packages.WALLS[11]
    report = "demo-wall-qa-m02"
    bad["assets"][report]["checks"][11]["rule_version"] = "2"
    new["assets"][report]["checks"][11]["value"] = "60 min"
    return _spec(
        "bim_rule_pack_review", key, "Chạy lại bộ quy tắc W01 trên 12 tường IFC4, tách thuộc tính thiếu và giá trị rỗng.",
        "Chuyên gia BIM và trưởng nhóm dựng hình",
        "Trong 12 tường, tường 11 thiếu FireRating, tường 12 có giá trị rỗng nên 12 − 2 = 10 đạt. "
        "Bổ sung giá trị tường 12 thì 11 đạt. W01 chỉ kiểm có nội dung, chưa đánh giá khả năng chịu lửa.",
        "demo-wall-scope", "Cho tôi danh sách 12 GlobalId tường IFC4 thuộc phạm vi mô hình M02 được không?",
        "Dòng tường 12 ghi W01 phiên bản 2 khác bản 1 của bộ quy tắc. Trả nhóm kiểm xuất lại đúng phiên bản.",
        "Bản quan sát tường 12 có giá trị 60 min. Khi trùng cùng GlobalId và W01 phải giữ chờ một đối tượng.",
        (base, _at(11, key, "fail", dict(actual="", change="new_failure"), expected_checks=12, passed=10, failed=2)),
        (bad, _at(11, key, "unknown", dict(change="unconfirmed"), passed=10, failed=1, unknown=1)),
        (new, _at(11, key, "pass", dict(actual="60 min"), passed=11, failed=1, new_failures=0)),
        (_repeat(new, report, 11, "checks"), _at(11, key, "unknown", expected_checks=12, checked=11, unknown=1)))


def _consultant(case):
    base, bad, new = _versions(case)
    evidence = "demo-eir-evidence"
    bad["assets"][evidence]["links"][5]["scope"] = "PILOT-C"
    record = "qa-eir-08-r02"
    new["assets"][record] = packages._confirmation("R02", [
        dict(locator="Dòng 1", requirement_id="EIR-08", format="JSON", confirmer="Tư vấn kiểm độc lập",
             outcome="pass", report=None, basis=None),
    ])
    new["assets"][evidence]["links"][5]["source"] = packages._source(new["assets"], record, "R02", "Dòng 1")
    return _spec(
        "bim_requirements_trace", "EIR-08", "Rà tám yêu cầu thông tin BIM tại M2, chỉ rõ EIR-08 còn vướng bằng chứng nào.",
        "Tư vấn BIM và đại diện bên thuê",
        "8 yêu cầu trừ EIR-06, EIR-07 thiếu chứng cứ và EIR-08 sai lần sửa còn 5 đủ nguồn. "
        "Thay biên bản EIR-08 đúng R02 thì có 6 đủ nguồn và 2 việc còn chờ.",
        "demo-eir-evidence", "Cho tôi bảng liên kết yêu cầu với bằng chứng giao nộp ở mốc M2 của PILOT-B được không?",
        "EVD-08 dẫn sang PILOT-C. Trả nhóm giao nộp đối chiếu phạm vi PILOT-B và lần sửa R02.",
        "Thay nguồn EIR-08 bằng biên bản R02. Hai dòng trùng EVD-08 phải trả lại để xác định một căn cứ duy nhất.",
        (base, _at(7, "EIR-08", "unknown", dict(state="wrong_revision"), supported=5, missing=2, pending=3)),
        (bad, _at(7, "EIR-08", "unknown", dict(state="insufficient"), supported=5, insufficient=1)),
        (new, _at(7, "EIR-08", "pass", dict(state="supported"), supported=6, missing=2, pending=2)),
        (_repeat(new, evidence, 5, "links"), _at(7, "EIR-08", "unknown", requirements=8, supported=5, pending=3)))


def _shop(case):
    base, bad, new = _versions(case)
    source = "demo-shop-checks"
    bad["assets"][source]["dimensions"][0]["sheet_revision"] = "R02"
    segments = new["assets"][source]["dimensions"][0]["segments"]
    segments[0]["actual"], segments[1]["actual"] = 1200, 1800
    return _spec(
        "shopdrawing_package_review", "S-05", "So chuỗi kích thước BX trên tờ Shopdrawing S-05 với chi tiết và RFI còn mở.",
        "Chủ trì MEP và trưởng nhóm Shopdrawing",
        "1.202 + 1.798 = 3.000 mm đúng tổng nhưng X1 và X2 lệch +2 và −2 mm, đều vượt 1 mm. "
        "Sau sửa hai đoạn khớp. RFI-17 vẫn mở nên chỉ tờ S-06 đủ căn cứ trình kiểm.",
        "demo-shop-register-r03", "Cho tôi danh mục tờ Shopdrawing gói T05-B bản R03 có S-05 và S-06 được không?",
        "Chuỗi BX tham chiếu S-05 bản R02 trong khi danh mục là R03. Trả nhóm triển khai kiểm đúng tờ.",
        "Thay số đo X1 và X2 bằng 1.200 và 1.800 mm. Lặp BX thì giữ chờ cả chuỗi, chưa tính tổng hai lần.",
        (base, _at(7, "S-05", "fail", dict(segment_id="X1", delta=2), failed_segments=2, passed_totals=1)),
        (bad, _at(7, "S-05", "unknown", dict(chain_id="BX"), unverified_chains=1, passed_totals=0)),
        (new, _at(7, "S-05", "pass", dict(delta=0), failed_segments=0, passed_segments=2, ready_for_review=1,
                  held_sheets=1, open_rfis=1)),
        (_repeat(new, source, 0, "dimensions"), _at(7, "S-05", "unknown", unverified_chains=1, passed_segments=0)))


def cases():
    site, bim = design.cases(), packages.cases()
    return {
        "vn-survey-engineer": _survey(site["survey_point_compare"]),
        "vn-construction-surveyor": _built(),
        "vn-geotechnical-engineer": _geo(site["geo_sample_trace"]),
        "vn-architect": _rooms(site["design_room_reconcile"]),
        "vn-interior-designer": _finishes(site["design_finish_reconcile"]),
        "vn-landscape-architect": _landscape(site["landscape_interface_review"]),
        "vn-structural-engineer": _structure(),
        "vn-mep-engineer": _mep(),
        "vn-bim-modeler": _model(),
        "vn-bim-coordinator": _federation(),
        "vn-bim-manager": _manager(),
        "vn-bim-specialist": _specialist(bim["bim_rule_pack_review"]),
        "vn-bim-consultant": _consultant(bim["bim_requirements_trace"]),
        "vn-shopdrawing-engineer": _shop(bim["shopdrawing_package_review"]),
    }
