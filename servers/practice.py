"""Role-specific document packages dispatched only by registered read-only reviews."""
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from hashlib import sha256
import json
import re

from servers.storage import check, encode, valid_id


@dataclass(frozen=True)
class Assignment:
    code: str
    role_id: str
    tool: str
    skill: str
    title: str
    en: str
    first: str
    domain: str
    new: bool
    worker: object

    @property
    def profile(self):
        return "review-" + self.code.lower() + "-v1"


@lru_cache(maxsize=1)
def directory():
    # Only modules reviewed and shipped at this milestone can run.
    from servers import (period_controls, period_management, equipment_loads, airflow_review,
                         print_coordination, field_records, trade_quantities, trade_trace, supply_dates,
                         quantity_revisions, payment_evidence, survey_epochs, ground_references,
                         room_openings, delivery_versions, permit_operations, asset_requirements)
    jobs = [
        Assignment(
            "R17", "vn-site-manager", "site_shift_review", "crew-shift-handover",
            "Phân bổ một biên bản cho nhiều mũi",
            "Allocate one inspection quantity across work fronts",
            "Nối ca, khu, mã việc, phiếu của tổ, số và dòng biên bản, lần sửa, đơn vị cùng bảng phân bổ "
            "đã xác nhận. So cả tổng biên bản và sản lượng từng mũi trước khi lập giao ban.",
            "", False, period_management.review,
        ),
        Assignment(
            "R18", "vn-planning-engineer", "project_controls_reconcile_periods", "project-period-review",
            "Chốt hai tuần liên tiếp từ MS Project và Excel",
            "Reconcile two schedule updates from MS Project and Excel",
            "Nhận hai bản chốt, BaselineID, TaskUID, WBS, BOQ, lịch, bảng chuyển mã, sản lượng, biên "
            "bản và giờ công. Khai rõ đầu vào là toàn lịch sử hay phần phát sinh. Tách sửa hồi tố khỏi "
            "việc mới.",
            "schedule", True, period_controls.review,
        ),
        Assignment(
            "R19", "vn-project-coordinator", "rfi_revision_review", "rfi-revision-review",
            "Theo việc sau họp độc lập với phản hồi RFI",
            "Track meeting actions after an RFI response",
            "Nhập biên bản họp, dòng quyết định, mã RFI, phiên bản bản vẽ, việc phụ thuộc, người nhận, "
            "hạn và bằng chứng hoàn thành. Liên kết nhiều việc với một phản hồi. Giữ dấu vết khi đổi "
            "người nhận.",
            "", False, period_management.review,
        ),
        Assignment(
            "R20", "vn-project-manager", "project_forecast_review", "project-forecast-review",
            "Giải trình biến động dự báo giữa hai kỳ",
            "Explain forecast movements across reporting periods",
            "Nối hai bảng chốt cùng gói, WBS, mã chi phí, cam kết, chi phí thực tế và dự tính còn lại. "
            "Giữ đồng tiền, cơ sở giá và thời điểm. Dẫn chứng từ cho từng khoản chuyển nhóm, so riêng "
            "các kịch bản.",
            "", False, period_management.review,
        ),
        Assignment(
            "R27", "vn-structural-engineer", "csi_model_audit", "csi-analysis-review",
            "Truy tải thiết bị từ hồ sơ cơ điện tới bảng gán tải CSI",
            "Trace equipment loads into CSI assignments",
            "Ghép mã máy, khối lượng hoặc lực theo trường đã khai, sơ đồ gối, hệ trục, quy ước dấu, "
            "trường hợp tải, kN và mã lần chạy. Tách bảng xuất theo sản phẩm và phiên bản. Tỷ lệ phân "
            "bổ phải do kỹ sư cung cấp.",
            "", False, equipment_loads.review,
        ),
        Assignment(
            "R28", "vn-mep-engineer", "mep_airflow_reconcile", "mep-test-balance",
            "Đối chiếu phiếu đo cân bằng gió với thiết kế",
            "Balance measured airflow against design",
            "Nhận bảng thiết kế, mã hệ và đầu cuối, phiếu đo, chế độ, mã thiết bị đo, ngày, căn cứ dung "
            "sai và đơn vị L/s hoặc m³/h. Nối với kết quả `mep_connection_reconcile` cùng phiên bản.",
            "design", True, airflow_review.review,
        ),
        Assignment(
            "R29", "vn-bim-modeler", "revit_change_reconcile", "revit-change-reconcile",
            "Truy thay đổi mô hình đến khung nhìn và tờ PDF",
            "Trace a model change to views and printed sheets",
            "Nhập phiếu thay đổi, mã ổn định của phần tử, quan hệ với khung nhìn hoặc bảng thống kê, "
            "danh mục tờ trước và sau, bảng đổi số tờ, PDF và phiếu chuyển. So mã tài liệu, trang, lần "
            "sửa và dấu tệp.",
            "", False, print_coordination.review,
        ),
        Assignment(
            "R30", "vn-bim-coordinator", "clash_bcf_review", "clash-bcf-review",
            "Theo vấn đề phối hợp khi đối tượng đổi GUID",
            "Follow coordination issues when GUIDs change",
            "Nhận hai bản trích vấn đề, cặp bộ môn, tầng, mã lần kiểm, GUID, vị trí mm và bảng đổi mã "
            "có xác nhận. Chỉ nối sau khi `bim_federation_preflight` xác nhận phạm vi có thể so. Giữ mã "
            "chủ đề BCF.",
            "", False, print_coordination.review,
        ),
        Assignment(
            "R36", "vn-shopdrawing-engineer", "shopdrawing_print_check", "shopdrawing-print-review",
            "Kiểm bản in thử theo từng tờ và khung nhìn",
            "Check shop drawing proofs by sheet and viewport",
            "Chốt tờ, trục, tầng, bản nền và RFI. Dùng kết quả `shopdrawing_package_review` rồi ghép "
            "PDF, SHA-256, trang, khổ, khung nhìn, tỷ lệ, đoạn đối chứng và phiếu đo. Tách tỷ lệ từng "
            "khung trên cùng tờ, ghi rõ trang không theo tỷ lệ.",
            "docs", True, print_coordination.review,
        ),
        Assignment(
            "R01", "vn-foreman", "site_output_reconcile", "crew-shift-handover",
            "Chuyển người giữa hai tổ trong một ca",
            "Track a worker moving between crews",
            "Nhận bảng công hai tổ, mã người đã ẩn danh, mũi, thời điểm và phiếu điều chuyển. Đối chiếu "
            "từng khoảng theo giờ địa phương với phiếu. Tách thời gian nghỉ đã ghi khỏi khoảng chưa rõ, "
            "không tự phân bổ giờ.",
            "", False, field_records.review,
        ),
        Assignment(
            "R02", "vn-site-engineer", "site_output_reconcile", "site-diary-review",
            "Nhật ký theo bản vẽ có hiệu lực tại giờ thi công",
            "Check the drawing revision in force at the time of work",
            "Nối dòng nhật ký với WBS, tầng, trục, ô chờ, số tờ, lần sửa và giờ nhận theo sổ phát hành. "
            "So thời điểm làm với căn cứ thay thế. Không lấy tên tệp mới nhất làm bản có hiệu lực.",
            "", False, field_records.review,
        ),
        Assignment(
            "R03", "vn-site-qa-qc", "qa_test_trace", "inspection-sample-trace",
            "Truy mẫu thử đến các biên bản cần kiểm lại",
            "Trace test samples to affected inspection records",
            "Nhập mã mẫu, mã lô vật liệu, vị trí, tuổi mẫu theo ngày, chỉ tiêu, đơn vị, số phiếu và "
            "quan hệ thay thế. Nối với kết quả `qa_inspection_dossier` và `site_evidence_review`. Kiểm "
            "quyền dùng bản thay thế trước khi cập nhật danh sách tham chiếu.",
            "qto", True, field_records.review,
        ),
        Assignment(
            "R04", "vn-hse-engineer", "hse_roster_reconcile", "hse-shift-coverage",
            "Đối chiếu người dự phổ biến đầu ca và người có mặt",
            "Compare shift attendance with safety briefing records",
            "Nhận danh sách phổ biến, bảng công, phiếu chuyển, chủ đề, ca, khu vực, thời điểm và mã "
            "người ẩn danh. Đối chiếu hai chiều, loại dòng lặp có cùng căn cứ. Không suy từ trùng họ "
            "tên hoặc ảnh điểm danh.",
            "docs", True, field_records.review,
        ),
        Assignment(
            "R05", "vn-equipment-operator", "equipment_shift_review", "equipment-shift-log",
            "Ghép phiếu nhiên liệu đúng máy và ca qua đêm",
            "Reconcile fuel tickets over a night shift",
            "Ghép mã máy, đầu và cuối ca, múi giờ, số phiếu, dòng cấp, số lít, chứng từ trả và nơi "
            "nhận. Chốt cách tính phiếu đúng thời điểm giao ca. Không suy mức tiêu hao từ lượng cấp.",
            "", False, trade_quantities.review,
        ),
        Assignment(
            "R06", "vn-formwork-worker", "site_transfer_reconcile", "material-transfer",
            "Quy đổi kiện phụ kiện theo đúng quy cách lô",
            "Convert accessory packs using the issued batch specification",
            "Nhận nhãn kiện, mã phụ kiện, lô, phiếu giao nhận, quy cách cái/hộp có hiệu lực và số đếm "
            "lẻ. Giữ đơn vị gốc, xử lý riêng hộp đã mở và phiếu trả.",
            "", False, trade_quantities.review,
        ),
        Assignment(
            "R07", "vn-mason", "site_output_reconcile", "masonry-shift-output",
            "Tách đoạn tường xây khỏi hai mặt trát",
            "Separate wall construction from plastering on each face",
            "Nối mã đoạn tường vật lý, tầng, trục, phòng hai phía, mặt, công tác, quy tắc trừ ô và lần "
            "sửa. Chỉ gộp khi có bản đối chiếu xác nhận đó là cùng một đoạn.",
            "", False, trade_quantities.review,
        ),
        Assignment(
            "R08", "vn-mep-installer", "site_evidence_review", "mep-installation-handover",
            "Theo dõi thiết bị chuyển phòng theo số sê-ri",
            "Track installed equipment by serial number and room",
            "Kết nối phiếu xuất kho, mã thiết bị, sê-ri, ảnh nhãn đã được xác nhận, phòng, thời điểm "
            "lắp hoặc chuyển và phiếu thử tương ứng. Giữ lịch sử từng vị trí.",
            "", False, trade_trace.review,
        ),
        Assignment(
            "R09", "vn-rebar-worker", "site_transfer_reconcile", "material-transfer",
            "So thẻ bó với quy cách từng thanh trên bảng thống kê thép",
            "Reconcile bundle tags with individual bar marks",
            "Đội kỹ thuật cung cấp bảng thống kê cắt uốn đã kiểm qua `rebar-bbs`. Ghép thẻ bó theo cấu "
            "kiện, ký hiệu thanh, lần sửa, mác, đường kính và chiều dài mm. Tách đếm thanh khỏi tính "
            "khối lượng.",
            "", False, trade_trace.review,
        ),
        Assignment(
            "R10", "vn-welder", "weld_history_review", "weld-traceability",
            "Truy vật liệu hàn theo mối và lượt sửa",
            "Trace welding consumables by joint and repair pass",
            "Ghép phiếu cấp và hoàn, giờ, mã thợ, tổ, mối, vật liệu, mã lô, số lượt sửa và báo cáo "
            "tương ứng. Cho phép chứng từ chỉ đích danh mối, không tự chọn lô gần giờ nhất.",
            "", False, trade_trace.review,
        ),
        Assignment(
            "R11", "vn-site-storekeeper", "stock_movement_review", "material-transfer",
            "Đối chiếu từng đợt giao với phiếu nhập",
            "Match deliveries to receipt lines",
            "Nhập mã đơn mua, dòng hàng, đợt, địa điểm, quy cách, lô, đơn vị, phiếu giao, phiếu cân khi "
            "hồ sơ yêu cầu và phiếu nhập. Phân biệt đã đến cổng với đã nhập và khả dụng.",
            "", False, supply_dates.review,
        ),
        Assignment(
            "R12", "vn-tender-engineer", "tender_addendum_review", "tender-addendum-review",
            "Theo chuỗi phụ lục thay thế nhau",
            "Track successive tender addenda",
            "Nhập BOQ gốc, số phụ lục, lần sửa bị thay thế, mã dòng, quy cách, đơn vị, đơn giá và biểu "
            "dự thầu. Dựng chuỗi thay thế theo căn cứ phát hành, không theo thứ tự tên tệp.",
            "", False, quantity_revisions.review,
        ),
        Assignment(
            "R13", "vn-procurement", "procurement_delivery_review", "procurement-delivery-review",
            "Phân bổ một nguồn hàng cho nhiều mũi",
            "Allocate one delivery across work fronts",
            "Ghép nhu cầu theo mã hàng, quy cách, mũi, ngày cần, kho, đợt giao và phần đã dành. Giữ "
            "lịch ưu tiên có nguồn. Nếu chưa có ưu tiên, chỉ tính thiếu tổng, chưa gán cho mũi.",
            "", False, supply_dates.review,
        ),
        Assignment(
            "R14", "vn-quantity-surveyor", "qs_period_review", "qs-period-review",
            "Giữ khối lượng khi cấu kiện tách hoặc gộp",
            "Preserve quantities across component splits and merges",
            "Nhận BOQ, vị trí, hai lần trích, GUID cũ và mới, bảng chuyển mã do thiết kế xác nhận, đơn "
            "vị và lũy kế kỳ trước. Dùng `qto_diff` để tìm phần thay đổi rồi đối chiếu bảo toàn khối "
            "lượng từng nhóm.",
            "", False, quantity_revisions.review,
        ),
        Assignment(
            "R15", "vn-contract-claims", "contract_event_trace", "contract-event-trace",
            "Truy sự kiện, thông báo và phản hồi hợp đồng",
            "Follow contract events, notices and responses",
            "Nối mã sự kiện với chỉ thị, trang nguồn, biên nhận, nhật ký, phản hồi, lịch và quy tắc "
            "thời gian do người quản lý hợp đồng cấp. Phân biệt ngày phát hành, ngày nhận và ngày ghi "
            "sổ.",
            "cost", True, payment_evidence.review,
        ),
        Assignment(
            "R16", "vn-site-accountant", "material_invoice_reconcile", "invoice-allocation-review",
            "Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập",
            "Reconcile a combined invoice with purchase orders and returns",
            "Nhận số đơn mua, mã dòng, phiếu nhập, quy cách, đơn vị, dòng hóa đơn và bảng phân bổ. Tách "
            "số tiền, khối lượng, chứng từ điều chỉnh và bằng chứng chi. Không suy đã trả từ hóa đơn.",
            "cost", True, payment_evidence.review,
        ),
        Assignment(
            "R21", "vn-survey-engineer", "survey_point_compare", "survey-control-review",
            "Kiểm khép tuyến thủy chuẩn từ sổ đo",
            "Close a levelling run against its benchmarks",
            "Thêm cách kiểm tuyến từ mốc đầu, mốc cuối, sổ đọc mia sau và trước, mã trạm, thứ tự điểm, "
            "ngày đo và dung sai được cấp. Giữ cao độ m, sai số khép mm. Kiểm liên tục và lặp trạm "
            "trước khi cộng.",
            "", False, survey_epochs.review,
        ),
        Assignment(
            "R22", "vn-construction-surveyor", "survey_point_compare", "survey-control-review",
            "Truy điểm hoàn công theo trạm và đợt đo",
            "Trace as-built points to survey setups and campaigns",
            "Nhập danh mục trạm, nhật ký thiết bị, đợt đo, mốc, vị trí, ngày giờ, mã điểm dạng chữ và "
            "bản thiết kế đối chứng. Khi thay mốc, xác định tập điểm và biên bản bị ảnh hưởng.",
            "", False, survey_epochs.review,
        ),
        Assignment(
            "R23", "vn-geotechnical-engineer", "geo_water_level_review", "geotech-water-observations",
            "Đối chiếu chuỗi quan trắc nước theo hố",
            "Review water level observations by borehole",
            "Nhận mã hố và ống, cao độ điểm đọc, độ sâu đo xuống, thời điểm, đơn vị, hệ cao độ và bản "
            "thông số mà nhóm móng đang dùng. Tách khi thay đầu ống hoặc chưa có liên hệ giữa hai mốc.",
            "design", True, ground_references.review,
        ),
        Assignment(
            "R24", "vn-architect", "design_door_reconcile", "door-schedule-review",
            "Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê",
            "Reconcile door schedules, plans and elevations",
            "Nhận danh mục cửa, trích mặt bằng, mặt đứng, bảng nối mã phòng, quy ước hướng nhìn, tầng, "
            "số tờ, lần sửa, loại kích thước và mm. So cùng loại kích thước, không trộn kích thước "
            "thông thủy với ô chờ.",
            "design", True, room_openings.review,
        ),
        Assignment(
            "R25", "vn-interior-designer", "design_finish_reconcile", "room-finish-review",
            "Kiểm kích thước đồ đóng theo ô chờ thực đo",
            "Check joinery against measured openings",
            "Nhận bản triển khai tủ, kích thước lọt lòng đã đo ở nhiều cao độ, lớp hoàn thiện, khe theo "
            "phiếu, đầu chờ điện và lần sửa. Giữ vị trí từng số đo và thống nhất mm. Không trừ lớp hoàn "
            "thiện hai lần.",
            "", False, room_openings.review,
        ),
        Assignment(
            "R26", "vn-landscape-architect", "landscape_interface_review", "landscape-interface-review",
            "Đối chiếu vùng bảo vệ cây và tuyến ngầm",
            "Check tree protection zones against buried utilities",
            "Nhận mã cây, tâm hoặc ranh bảo vệ, đường gấp khúc tuyến, lần đo, hệ tọa độ, đơn vị và cách "
            "đo khoảng cách trong hồ sơ. Tách tuyến dự kiến, chưa đo và đã xác nhận. Kiểm cả hình chiếu "
            "lên đoạn lẫn đầu mút.",
            "", False, ground_references.review,
        ),
        Assignment(
            "R31", "vn-bim-manager", "cde_check_delivery", "bim-delivery-readiness",
            "Xác nhận đúng tệp nhận, tệp đã kiểm và tệp chuyển tiếp",
            "Verify the received, reviewed and forwarded files",
            "Nhận ID tệp, mã phiên bản của nơi lưu, gói, mốc, tệp được phép đọc, biên nhận và biên bản "
            "kiểm. Đối chiếu SHA-256 tính từ tệp với cả hai bản ghi. Nối các gói chuyển tiếp theo đúng "
            "phiên bản. Không dùng ETag thay cho SHA-256.",
            "", False, delivery_versions.review,
        ),
        Assignment(
            "R32", "vn-permit-specialist", "permit_dossier_review", "permit-dossier-review",
            "Theo từng vòng bổ sung hồ sơ cùng chỉ tiêu",
            "Trace permit revisions and responses by request",
            "Nối mã hồ sơ, địa điểm, khối, chỉ tiêu, yêu cầu, vòng, lần sửa tờ, phản hồi và biên nhận. "
            "Dùng danh mục và căn cứ do người phụ trách xác minh theo thời điểm. Không tự suy thời hạn.",
            "", False, permit_operations.review,
        ),
        Assignment(
            "R33", "vn-facility-manager", "fm_workorder_review", "fm-workorder-review",
            "Chuyển tiếp phiếu quá hạn ngoài kỳ báo cáo",
            "Carry overdue work orders into the next shift",
            "Nhận phiếu mở đầu kỳ, thay đổi trạng thái, tài sản, số sê-ri, hạn ngày hoặc giờ máy, phiếu "
            "đóng và người nhận ca. Nối bằng mã phiếu, nhóm theo căn cứ đến hạn và giữ lịch sử mở lại "
            "phiếu.",
            "", False, permit_operations.review,
        ),
        Assignment(
            "R34", "vn-bim-specialist", "bim_rule_pack_review", "bim-rule-authoring",
            "Xác định đúng đối tượng phải áp dụng quy tắc",
            "Determine the applicable BIM rule population",
            "Nhận bộ quy tắc, danh mục đối tượng độc lập, phiên bản phân loại, mã đối tượng, thuộc "
            "tính, kiểu dữ liệu, cấp kiểu hay cá thể và ngoại lệ có căn cứ. Tách nhóm áp dụng, ngoài "
            "phạm vi và chưa xác định trước khi đánh giá.",
            "", False, asset_requirements.review,
        ),
        Assignment(
            "R35", "vn-bim-consultant", "bim_requirements_trace", "bim-requirements-trace",
            "Đo mức đáp ứng yêu cầu theo danh mục tài sản độc lập",
            "Measure BIM compliance against an independent asset register",
            "Nối mục tiêu, mã yêu cầu, mốc, danh mục tài sản do bên thuê cấp, phiên bản dữ liệu bàn "
            "giao, trường bắt buộc và ngưỡng thí điểm. Đối chiếu từng mã kể cả tài sản vắng khỏi tệp "
            "nhận.",
            "", False, asset_requirements.review,
        ),
    ]
    check(len({x.code for x in jobs}) == len({x.role_id for x in jobs}) == len(jobs), "DUPLICATE_ASSIGNMENT")
    return {x.role_id: x for x in jobs}


def evidence_profiles():
    """Identifiers used by the R01–R36 workbook, including six crew logs."""
    return set(directory())


def matches(name):
    return any(job.tool == name for job in directory().values())


def using_manifest(name, args):
    return set(args) == {"source_id"} and matches(name)


def with_profiles(tool):
    """Keep every original signature closed. Never accept a mixture of two signatures."""
    from servers import reviews
    from servers.onboarding_schema import obj, string
    jobs = [job for job in directory().values() if job.tool == tool["name"] and not job.new]
    if not jobs:
        return tool
    result = dict(tool)
    profiles = ", ".join(job.profile for job in jobs)
    result["description"] += " For a revision review use source_id alone. Supported profiles: " + profiles + "."
    def alternatives(original, extra):
        return {"type": "object", "oneOf": [original, extra], "unevaluatedProperties": False}
    if set(tool["inputSchema"]["properties"]) != {"source_id"}:
        result["inputSchema"] = alternatives(tool["inputSchema"], obj(source_id=string()))
    if tool["name"] not in reviews.directory():
        result["outputSchema"] = alternatives(tool["outputSchema"], reviews.output_schema(tool["name"]))
    return result


def contracts():
    from servers.onboarding_schema import obj, string
    return {x.tool: (x.domain, x.en + ". Use an authorized " + x.profile +
                     " evidence manifest in this project. Draft results only.", obj(source_id=string()))
            for x in directory().values() if x.new}


def _text(value, limit=180):
    return type(value) is str and 0 < len(value) <= limit and value == value.strip() and value.isprintable()


def _scope(header):
    valid_id(header["project"])
    if header["mode"] == "project":
        check(header["project"].casefold() != "demo", "DEMO_PROJECT_REQUIRES_SAMPLE_MODE")
    check(_text(header["scope"]) and _text(header["revision"], 60) and _text(header["as_of"], 10)
          and date.fromisoformat(header["as_of"]).isoformat() == header["as_of"]
          and header["mode"] in ("sample", "project"), "INVALID_ASSIGNMENT_SCOPE")


def sources(ctx, key, header):
    """Reopen each listed table and verify the stored bytes before using its records."""
    refs = header["sources"]
    check(type(refs) is dict and 0 < len(refs) <= 64, "INVALID_ASSIGNMENT_REFERENCES")
    seen = {key}
    tables, locations = {}, {}
    for table, ref in sorted(refs.items()):
        valid_id(table)
        check(type(ref) is dict and set(ref) == {"asset_id", "revision", "sha256", "authorized"}
              and ref["authorized"] is True, "UNAUTHORIZED_TABLE " + table)
        asset = ref["asset_id"]
        valid_id(asset)
        if header["mode"] == "project":
            check(not any(re.match(r"(?:demo|sample)-r[0-9]{2}-", name, re.I) for name in (key, asset)),
                  "SAMPLE_ASSET_IN_PROJECT")
        check(asset not in seen and _text(ref["revision"], 60), "AMBIGUOUS_TABLE " + table)
        seen.add(asset)
        data = ctx.json(asset)
        check(ctx.revision(asset) == ref["sha256"], "CHANGED_TABLE " + table)
        check(type(data) is dict and set(data) == {"project", "scope", "revision", "table", "rows"}
              and data["table"] == table and data["revision"] == ref["revision"]
              and all(data[k] == header[k] for k in ("project", "scope")), "TABLE_SCOPE_MISMATCH " + table)
        rows = data["rows"]
        check(isinstance(rows, list) and len(rows) <= 10000, "SPLIT_TABLE " + table)
        for position, row in enumerate(rows, 1):
            check(isinstance(row, dict) and 0 < len(row) <= 180 and all(_text(k, 128) for k in row),
                  "INVALID_TABLE_ROW " + table)
            check(all(row.get(field, header[field]) == header[field] for field in ("scope", "project")),
                  "ASSIGNMENT_ROW_SCOPE_MISMATCH " + table + " " + str(position))
            row_id = row.get("id")
            valid_id(row_id)
            check((table, row_id) not in locations, "DUPLICATE_ROW_ID " + table + " " + row_id)
            locations[table, row_id] = dict(table=table, row_id=row_id, position=position,
                                             asset_id=asset, revision=ref["revision"])
        tables[table] = rows
    check(len(locations) <= 30000, "SPLIT_ASSIGNMENT")
    return tables, locations


def validate_manifest(key, manifest, job, ctx):
    check(set(manifest) == {"profile", "project", "scope", "revision", "as_of", "mode", "role_id", "sources"}
          and manifest["role_id"] == job.role_id, "WRONG_ASSIGNMENT_ROLE")
    _scope(manifest)
    return sources(ctx, key, manifest)


def _document(ctx, key, manifest, job):
    tables, locations = validate_manifest(key, manifest, job, ctx)
    original_hash = sha256(encode(tables)).digest()
    report = job.worker(job.code, manifest, tables)
    check(original_hash == sha256(encode(tables)).digest(), "MUTATED_SOURCE_TABLE")
    check(isinstance(report.get("rows"), list) and report["rows"], "EMPTY_ASSIGNMENT_REPORT")
    seen = set()
    for row in report["rows"]:
        pair = row["subject"], row["rule"]
        check(pair not in seen and _text(row["subject"], 512) and _text(row.get("recipient"), 256),
              "AMBIGUOUS_REPORT_ROW")
        seen.add(pair)
        links = row["links"]
        check(isinstance(links, list) and 0 < len(links) <= 500, "MISSING_ROW_EVIDENCE")
        records = []
        for link in links:
            check(isinstance(link, (list, tuple)) and len(link) == 2 and tuple(link) in locations,
                  "MISSING_LINK_TARGET")
            records.append(locations[tuple(link)])
        for field in ("mode", "project", "scope", "revision", "as_of"):
            name = "review_" + field
            check(name not in row, "RESERVED_REVIEW_KEY")
            row[name] = manifest[field]
        row["evidence_rows"] = records
        row["links"] = [list(link) for link in links]
    report.setdefault("data", {})["assignment"] = {k: v for k, v in manifest.items() if k != "sources"}
    # Use the same key order in rendered examples and in stored JSON.
    return json.loads(encode(report))


def dispatch(ctx, name, args):
    """Return None only for the original input contract. Profiles cannot reroute a call."""
    if set(args) != {"source_id"}:
        return None
    jobs = [j for j in directory().values() if j.tool == name]
    if not jobs:
        return None
    key = args["source_id"]
    if ctx.kind(key) != "json":
        return None
    source = ctx.json(key)
    profile = source.get("profile") if isinstance(source, dict) else None
    for job in jobs:
        if job.profile == profile:
            return _document(ctx, key, source, job)
    if any(j.new for j in jobs) or (type(profile) is str and re.fullmatch("review-r[0-9]{2}-v[0-9]+", profile)):
        raise ValueError("UNSUPPORTED_ASSIGNMENT_PROFILE")
    return None


def review(name, args, ctx):
    result = dispatch(ctx, name, args)
    check(result is not None, "EXPECTED_ASSIGNMENT_PACKAGE")
    return result
