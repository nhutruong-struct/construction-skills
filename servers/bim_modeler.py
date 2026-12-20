"""BIM Modeler coaching cards. No bridge invocation, approvals or project writes."""

from servers.onboarding_schema import obj, pick, string, tool
from servers.storage import check
from servers.work_router import direct_tools, has_peer


# The key is an input to the stage, not a claim that an action was carried out.
_STAGES = {
    "handover": {
        "title": "Nhận phiếu việc và hồ sơ thiết kế",
        "requires": {
            "ticket": "Phiếu việc ghi bộ môn, tầng, khu vực, phạm vi và hạn giao",
            "source": "Mã hồ sơ được phép sử dụng, lần sửa và người bàn giao",
        },
        "actions": [
            "Ghi một dòng cho từng yêu cầu. Tách hạng mục cần dựng, cần sửa và chỉ cần kiểm tra.",
            "So phiếu với danh mục bản vẽ. Đánh dấu CHO nếu có hai lần sửa khác nhau mà chưa rõ bản áp dụng.",
        ],
        "deliverable": "Sổ nhận việc có mã nguồn, lần sửa, phạm vi, người xử lý và hạn.",
        "review": "Trưởng nhóm xác nhận phạm vi. Chuyển mâu thuẫn thiết kế cho kỹ sư phụ trách.",
        "practice": "Phiếu A17 ghi thay mã ba cửa tầng 5. Bạn có bảng cửa R02 và mặt bằng R03. Cần hỏi gì trước?",
    },
    "preflight": {
        "title": "Kiểm tra mô hình trước khi dựng",
        "requires": {
            "bep": "Kế hoạch thực hiện BIM (BEP) và yêu cầu thông tin áp dụng cho đợt giao",
            "model_copy": "Bản làm việc hoặc bản trích được phép dùng, có tên và phiên bản",
        },
        "actions": [
            "Ghi mã tài liệu, đơn vị, phiên bản liên kết và trạng thái chỉ đọc. Xác minh đúng tài liệu kể cả khi có hai tệp trùng tên.",
            "So trục, cao độ tầng, điểm khống chế và hướng với mô hình chuẩn. Ghi từng chênh lệch theo đơn vị dự án.",
            "Thống kê phạm vi ban đầu theo tầng và loại. Kiểm tra quyền sở hữu, nhóm làm việc (workset) và phần tử chủ (host).",
        ],
        "deliverable": "Bảng kiểm bản làm việc, liên kết, vị trí chuẩn và số lượng trước khi sửa.",
        "review": "Báo điều phối viên khi sai liên kết hoặc lệch mốc. Không tự dịch chuyển mô hình hay đổi tọa độ dùng chung.",
        "practice": "Tầng 5 có cao độ 16.800 mm trên bản vẽ và 16.850 mm trong tệp liên kết. Ghi nhận chênh lệch thế nào?",
    },
    "model": {
        "title": "Lập danh sách các đối tượng cần dựng mới hoặc cập nhật",
        "requires": {
            "geometry": "Trục, tầng, liên kết, tọa độ và đơn vị đã đối chiếu",
            "selection": "Danh sách đối tượng hoặc vị trí đích, số lượng trước và phạm vi ảnh hưởng",
            "bindings": "Family, Type, host, workset và cách gán tham số đã đối chiếu theo yêu cầu",
        },
        "actions": [
            "Nhóm các đối tượng theo tầng, khu vực và loại. Ghi mã phần tử hiện có hoặc mã tạm cho phần tử mới, kích thước, cao độ và nguồn.",
            "Với tham số dùng chung, so mã định danh GUID, kiểu dữ liệu và cấp gán từng đối tượng (Instance) hay cả loại (Type).",
            "Lập một dòng so sánh giá trị trước và sau khi cập nhật. Chỉ đề xuất thử một phần tử trên bản sao, nêu cách hoàn tác và các đối tượng phải giữ nguyên.",
        ],
        "deliverable": "Bảng đề xuất thay đổi theo từng đối tượng, ghi rõ giá trị cũ, giá trị mới, đơn vị tính và mã phiếu.",
        "review": "Trưởng nhóm kiểm tra danh sách đối tượng. Dừng nếu sửa Type lan ra ngoài danh sách, thiếu Family hoặc xung đột quyền sở hữu.",
        "practice": "A17 ghi D501, D502, D503 cùng Type với 15 cửa khác. Cần tra thông tin nào trước khi đề xuất sửa AssetCode?",
    },
    "verify": {
        "title": "Kiểm tra lại dữ liệu sau khi cập nhật",
        "requires": {
            "change_record": "Danh sách thay đổi thực tế có ID, dữ liệu trước và sau cùng bản mô hình cần kiểm",
        },
        "actions": [
            "Tra lại ID từ đúng tài liệu, kiểm vị trí, tầng, host, Family, Type và giá trị tham số theo phiếu.",
            "Lấy số lượng đầu kỳ cộng số thêm mới, trừ số đã bỏ rồi đối chiếu với số lượng cuối kỳ. Kiểm tra mã trùng, đối tượng ngoài phạm vi và các cảnh báo mới.",
            "Đối chiếu mặt bằng, mặt cắt và bảng thống kê. Ghi ảnh hoặc mã báo cáo cho từng ngoại lệ và nêu phần chưa kiểm.",
        ],
        "deliverable": "Nhật ký tự kiểm có mã đối tượng, kết quả, nguồn minh chứng và người cần xử lý.",
        "review": "Nếu chưa rõ kết quả thao tác trước, dừng lại và kiểm tra phản hồi của hệ thống. Không chạy lại lệnh để thử.",
        "practice": "Sau khi cập nhật ba mã cửa, bảng thống kê vẫn có 18 cửa nhưng 4 mã đã đổi. Bạn sẽ truy ngược từ đâu?",
    },
    "publish": {
        "title": "Chuẩn bị gói xuất để trình kiểm",
        "requires": {
            "self_check": "Bảng tự kiểm kèm kết quả xử lý sai khác và giới hạn đã kiểm",
            "export_setup": "Danh mục đầu ra, quy tắc đặt tên, lần sửa và cấu hình xuất của dự án",
        },
        "actions": [
            "Lập danh mục các bản dự thảo. Với mỗi tờ, so số tờ, khung tên, tỷ lệ, phạm vi hiển thị của hình chiếu, nhãn và lề.",
            "Với IFC, ghi phiên bản, phạm vi và cấu hình tọa độ. Kiểm lại GlobalId, tầng, số lượng và thuộc tính theo quy tắc IDS nếu dự án có.",
            "Đối chiếu tệp đã xuất với danh mục, mở kiểm trang mẫu và ghi thiếu sót. Giữ ở khu vực làm việc nội bộ.",
        ],
        "deliverable": "Danh mục tệp dự kiến và kết quả kiểm bản xuất, có ghi rõ tệp còn thiếu.",
        "review": "Trưởng nhóm soát gói và các lỗi còn mở. Không tự ký, phát hành hoặc chuyển trạng thái hồ sơ.",
        "practice": "A17 có ba cửa cần giao mã tài sản. Bản IFC chỉ có hai mã, bản PDF đủ ba. Báo lỗi và giữ bằng chứng nào?",
    },
    "handoff": {
        "title": "Bàn giao và chuẩn bị ca sau",
        "requires": {
            "package": "Danh mục bản nháp, kết quả kiểm tệp và ngoại lệ còn mở",
            "recipient": "Người kiểm, đầu mối nhận, hạn xử lý và đầu việc tiếp theo",
        },
        "actions": [
            "Tách việc đã thực hiện, đã đối chiếu và đang chờ. Ghi mã phiếu, nguồn, lần sửa, tên tệp và tình trạng lưu.",
            "Nêu người cần xử lý từng vướng mắc, hạn và điều kiện mở lại. Soạn một câu nêu rõ vị trí cần người phụ trách kiểm tra.",
            "Ghi việc đầu tiên của ca sau và các nguồn phải kiểm lại nếu đổi phiên bản. Không tự gửi hoặc đồng bộ.",
        ],
        "deliverable": "Phiếu bàn giao ca, danh sách việc chờ và lời nhắc tiếp tục công việc.",
        "review": "Trưởng nhóm kiểm nhật ký. Điều phối viên BIM tiếp nhận theo quy trình dự án.",
        "practice": "Một cửa còn thiếu mã trong IFC, người kiểm nghỉ đến ngày mai. Soạn một dòng bàn giao có điều kiện để tiếp tục.",
    },
}

_OWNER = {code: step for step, stage in _STAGES.items() for code in stage["requires"]}


def workflow():
    """Ordered public cards for the offline page, with cumulative prerequisites."""
    cards, required = [], {}
    for step, stage in _STAGES.items():
        required.update(stage["requires"])
        cards.append(dict(step=step, title=stage["title"],
                          checklist=[dict(code=k, label=v) for k, v in required.items()],
                          actions=list(stage["actions"]), deliverable=stage["deliverable"],
                          review=stage["review"], practice="BÀI TẬP GIẢ ĐỊNH · " + stage["practice"]))
    return cards


def specs(mode):
    codes = {"type": "array", "items": pick(*_OWNER), "uniqueItems": True, "maxItems": len(_OWNER)}
    names = {"type": "array", "items": string(192), "maxItems": 512}
    result = obj(step=pick(*_STAGES), title=string(), checklist={
        "type": "array", "items": obj(code=pick(*_OWNER), label=string(256))},
        actions={"type": "array", "items": string(512)}, deliverable=string(256),
        review=string(512), practice=string(512), missing=codes,
        status=pick("blocked", "ready", "practice"), route=pick("RevitBridge", "Hub", "IFC", "manual", "mock"),
        tools=names, next_step=pick(*_STAGES, ""), guidance=string(1600))
    return [tool("bim_modeler_step",
                 "Guide a BIM Modeler in Vietnam through handover, preflight, model, verify, publish "
                 "(draft only) and handoff. Start with empty evidence. Reuse only checklist codes "
                 "supported by current source documents. Pass client-visible tool names or []. "
                 "No calls, permission grants, model edits or publication.",
                 obj(step=pick(*_STAGES), client_tools=names, evidence=codes), result)]


_READS = {
    "handover": ("revit_get_current_view_info",),
    "preflight": ("revit_get_current_view_info", "revit_list_worksets", "revit_get_selected_elements",
                  "revit_get_element_details", "revit_list_project_parameters"),
    "model": ("revit_get_selected_elements", "revit_get_element_details", "revit_get_element_parameters",
              "revit_get_type_parameters", "revit_survey_change_impact"),
    "verify": ("revit_get_element_details", "revit_get_element_parameters", "revit_get_type_parameters",
               "revit_get_change_records", "revit_get_failure_records"),
    "publish": ("revit_analyze_sheet_layout",),
    "handoff": ("revit_get_change_records",),
}


def _route(step, client_tools, available):
    """Select only read/target discovery calls from the advertised catalog."""
    if has_peer("revit", client_tools):
        peers, complete = direct_tools("revit", client_tools)
        if not complete:
            return ("RevitBridge", [], False,
                    "Thiếu công cụ xác minh đích RevitBridge. Kiểm tra lại kết nối trước khi đọc.")
        names = {n.removeprefix("mcp__RevitBridge__"): n for n in client_tools}
        return ("RevitBridge", peers + [names[n] for n in _READS[step] if n in names], True,
                "Đối chiếu PID, giờ mở và mã tài liệu trước khi đọc. Chỉ chọn đích đã được giao. "
                "Nếu thiếu lệnh chọn đích, chỉ dùng phiên đã ghim. Dừng nếu bị từ chối hoặc kết quả chưa rõ.")
    if {"native_status", "revit_read", "read_report"}.issubset(available):
        return ("Hub", ["native_status", "revit_read", "read_report"], True,
                "Chỉ dùng add-in của Hub đã ghim đúng PID, mã tài liệu và lần sửa. Đọc hết các trang báo cáo.")
    audit_ifc = step in ("verify", "publish")
    if "ifc_index" in available or (audit_ifc and "ifc_validate_ids" in available):
        files = ["inspect_asset", "ifc_index"]
        if audit_ifc:
            files.extend(["ifc_validate_ids", "bim_check_classification"])
        files.append("read_report")
        return ("IFC", [n for n in files if n in available], True,
                "Nếu có bản IFC đúng lần sửa đã nhập, dùng GlobalId để đối chiếu. Chỉ kiểm IDS khi đã có bộ quy tắc. "
                "IFC không xác nhận quyền sở hữu hoặc cách gán tham số trong Revit. Ghi rõ phần chưa kiểm.")
    forms = ["records_check", "read_report"] if step in ("verify", "handoff") and "records_check" in available else []
    return ("manual", [n for n in forms if n in available], True,
            "Dùng bảng trích xuất được phép chia sẻ. Đánh dấu phần chưa thể kiểm trên mô hình.")


def run(ctx, name, args, available):
    check(name == "bim_modeler_step", "UNKNOWN_MODELER_TOOL")
    step, evidence = args["step"], set(args["evidence"])
    check(step in _STAGES and evidence.issubset(_OWNER), "INVALID_MODELER_INPUT")
    steps = list(_STAGES)
    index = steps.index(step)
    card = workflow()[index]
    absent = [item for item in card["checklist"] if item["code"] not in evidence]
    missing = [item["code"] for item in absent]
    following = steps[index + 1] if index + 1 < len(steps) else ""
    if ctx.mode == "mock_mode":
        return dict(**card, missing=missing, next_step=following, status="practice", route="mock", tools=[],
                    guidance="Chỉ dùng dữ liệu giả định trong bài tập. Đợi người học thử một dòng rồi mới góp ý. "
                             "Không kết nối phần mềm hoặc đưa ví dụ vào hồ sơ thật.")

    route, tools, complete, note = _route(step, args["client_tools"], available)
    guidance = "Chỉ chuẩn bị bản nháp và kiểm tra. Không tự ghi, duyệt, gửi hoặc phát hành. "
    if missing:
        following = _OWNER[missing[0]]
        guidance += (f"Đánh dấu CHO và bàn giao phần vướng riêng. Cần kiểm “{absent[0]['label']}”. "
                     "Bạn đã nhận được thông tin này chưa? ")
    elif not complete:
        following = step
    else:
        guidance += "Các mục do người dùng khai báo cần đối chiếu lại khi đổi nguồn. "
    status = "blocked" if missing or not complete else "ready"
    return dict(**card, missing=missing, status=status, route=route, tools=tools, next_step=following,
                guidance=guidance + note)
