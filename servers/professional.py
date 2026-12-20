"""Task cues shared by the coach, offline examples and work_route.

Cues describe work, never a person's authority. Keep trade detection and access
checks separate from the selection of an evidence review.
"""
from dataclasses import dataclass
from servers import professional_cues
from servers.routing import normalize
from servers.route_rules import RULES


@dataclass(frozen=True)
class Task:
    skill: str
    roles: tuple
    title: str
    en: str
    ask: str
    first: str
    cues: tuple


TASKS = {}
SUPPLEMENTS = {}


def task(tool, skill, roles, title, en, ask, first, *cues):
    if tool in TASKS:
        raise ValueError("DUPLICATE_TASK")
    related = tuple("vn-" + s for s in roles.split())
    if related:
        related += tuple(k for k, row in RULES["positions"].items() if row["tool"] == tool)
    TASKS[tool] = Task(skill, related, title, en, ask, first,
                       tuple(normalize(c) for c in (tool, ask, *cues)))


PC = "planning-engineer project-coordinator project-manager"
STRUCT = "structural-engineer"
task("bim_rule_pack_review", "bim-rule-authoring", "bim-specialist bim-manager",
     "Kiểm bộ quy tắc BIM", "Review BIM rules",
     "Kiểm bộ quy tắc BIM và so lỗi thuộc tính giữa hai lần xuất IFC.",
     "Đối chiếu phiên bản thư viện, phạm vi, mã đối tượng, bộ quy tắc và hai lần kiểm. Tách thiếu, rỗng và ngoài phạm vi.",
     "bộ quy tắc BIM", "kiểm thư viện BIM", "chuẩn hóa tham số", "so lỗi thuộc tính", "BIM rule pack")
task("bim_requirements_trace", "bim-requirements-trace", "bim-consultant bim-manager",
     "Truy căn cứ đáp ứng yêu cầu BIM", "Trace BIM requirements",
     "Đối chiếu ma trận yêu cầu BIM với bằng chứng giao nộp đúng phiên bản.",
     "Lấy yêu cầu của bên thuê làm gốc, ghép theo mốc và lần sửa. Trình cả yêu cầu không có tệp.",
     "ma trận yêu cầu BIM", "rà yêu cầu giao nộp", "đánh giá yêu cầu BIM", "yêu cầu trao đổi thông tin",
     "bim requirements", "đánh giá EIR")
task("shopdrawing_package_review", "shopdrawing-package-review", "shopdrawing-engineer",
     "Kiểm bộ bản vẽ thi công", "Review a shop drawing package",
     "Kiểm bộ bản vẽ thi công tầng 5, kích thước từng đoạn và các RFI còn mở.",
     "Xác định bộ môn, tầng và tờ cần giao. Đối chiếu nền, mặt cắt, từng đoạn, thay đổi và RFI. Tách tờ chờ khỏi tờ có thể trình kiểm.",
     "bộ bản vẽ thi công", "triển khai bản vẽ lắp đặt", "hồ sơ shop", "làm shop MEP",
     "trình shop", "shop drawing package", "bộ shopdrawing")
task("csi_tables_import", "csi-analysis-review", STRUCT,
     "Đọc bảng xuất CSI", "Import CSI analysis tables",
     "Nhập bảng xuất ETABS theo cấu hình cột và đơn vị đã kiểm tra.",
     "Xác minh phần mềm, phiên bản, lần tính, phạm vi, cột gốc và đơn vị của từng bảng đã xuất. Không chạy phân tích.",
     "nhập bảng xuất", "đọc bảng ETABS", "đọc bảng SAP2000", "đọc bảng SAFE", "nhập bảng CSI", "import CSI")
task("csi_model_audit", "csi-analysis-review", STRUCT,
     "Đối chiếu mô hình tính và bản vẽ", "Check analysis and drawing revisions",
     "So bản tính ETABS với thay đổi lỗ mở trên bản vẽ dầm.",
     "Ghép cấu kiện, trục, tầng và lần sửa. Chuyển thay đổi chưa được tính lại cho người lập mô hình và người kiểm.",
     "so bản tính", "lần tính", "lỗ mở mới", "kiểm mô hình tính", "kiểm mô hình ETABS", "analysis revision")
task("csi_results_compare", "csi-analysis-review", STRUCT,
     "So hai lần phân tích", "Compare analysis results",
     "So hai lần phân tích CSI theo cấu kiện, vị trí và tổ hợp.",
     "Ghép trường hợp, bước tải, vị trí và thành phần cùng hệ trục. Không cộng các cực trị của bao tải.",
     "hai lần phân tích", "hai lần tính", "so kết quả CSI", "so kết quả ETABS", "compare CSI results")
task("structural_revision_reconcile", "structural-revision-review", STRUCT,
     "Đối chiếu phản lực chuyển xuống móng", "Reconcile foundation reactions",
     "Đối chiếu phản lực cột từ ETABS với bảng tải chuyển cho nhóm móng.",
     "Kiểm cùng tổ hợp, hướng trục, quy ước dấu và đơn vị. Trả chênh nhận trừ nguồn với hai dòng chứng cứ.",
     "phản lực", "tải chuyển", "chuyển tải xuống móng", "reaction transfer", "foundation reactions")
task("project_schedule_import", "project-controls", PC,
     "Nhập bản xuất MS Project", "Import a project schedule",
     "Nhập bản xuất MS Project và kiểm mã công việc cùng ngày chốt.",
     "Chốt mã dự án, phiên bản kế hoạch gốc, lịch, ngày dữ liệu và TaskUID. Dùng Excel, CSV hoặc XML đã xuất, không sửa MPP.",
     "nhập bản xuất MS Project", "nhập lịch project", "nạp tiến độ từ excel", "project xml", "import project schedule")
task("progress_quantity_track", "project-controls", PC + " site-engineer quantity-surveyor",
     "Theo dõi khối lượng theo kỳ", "Track quantities and progress",
     "Theo dõi khối lượng kế hoạch, đã làm và đã nghiệm thu theo từng mũi.",
     "Ghép BOQ, vị trí và TaskUID. Kiểm cùng đơn vị và kỳ. Tách khối lượng làm lại và số chờ nghiệm thu.",
     "theo dõi khối lượng", "tracking khối lượng", "sản lượng lũy kế", "theo dõi sản lượng", "track quantities")
task("labor_capacity_review", "project-controls", PC + " site-manager",
     "Kiểm nhân lực và năng suất", "Check crew capacity",
     "So giờ công, nhân lực từng ca và năng suất của đội thi công.",
     "Đối chiếu lịch tổ, tay nghề, giờ có mặt, phân công trùng và sản lượng mới trước khi tính năng suất.",
     "năng suất tổ", "giờ công", "theo dõi nhân lực", "biểu đồ nhân lực", "quá tải nhân lực", "crew capacity")
task("schedule_update_review", "project-controls", PC,
     "So phương án bù tiến độ", "Compare recovery plans",
     "So phương án bù tiến độ khi tăng từ 8 lên 10 người trong bốn ca.",
     "Từ khối lượng còn lại và năng suất có căn cứ, kiểm lịch từng ca, mặt bằng, nhân lực, ràng buộc và mốc bàn giao.",
     "bù tiến độ", "dự báo tiến độ", "điều chuyển tổ", "phương án nhân lực", "recovery plan")
task("project_controls_report", "project-controls", PC,
     "Lập báo cáo điều hành tuần", "Prepare the weekly controls report",
     "Lập báo cáo tuần về tiến độ, khối lượng và nhân lực trên Excel.",
     "Dùng cùng ngày chốt cho lịch, sản lượng, giờ công và các phương án. Giao bảng vướng mắc cùng dự thảo thay đổi cho PM.",
     "báo cáo điều hành tuần", "báo cáo kiểm soát dự án", "weekly controls report", "tiến độ khối lượng và nhân lực")
task("standard_lookup", "standards-trace", "",
     "Tra danh mục tiêu chuẩn", "Find standards and editions",
     "Tra danh mục tiêu chuẩn theo số hiệu, bộ môn và ngày áp dụng.",
     "Cần danh mục được phép đọc, địa bàn, bộ môn và ngày tra. Liệt kê các phiên bản, kiểm điều khoản chuyển tiếp và quyền đọc.",
     "tra tiêu chuẩn", "tra quy chuẩn", "tra danh mục tiêu chuẩn", "tra cứu tiêu chuẩn",
     "tra cứu quy chuẩn", "tra cứu TCVN", "tra TCVN", "tra QCVN", "look up standard")
task("standard_clause_trace", "standards-trace", "",
     "Truy vị trí điều khoản", "Trace clause references",
     "Kiểm căn cứ áp dụng và vị trí điều khoản theo chỉ dẫn kỹ thuật.",
     "Đối chiếu bản được dự án chọn, phạm vi, đơn vị và chỉ mục đã cấp quyền. Chỉ trả vị trí, người kiểm và nội dung cần xác nhận.",
     "vị trí điều khoản", "đối chiếu điều khoản tiêu chuẩn", "truy điều khoản", "căn cứ áp dụng", "clause trace")


task("site_output_reconcile", "site-diary-review", "site-engineer foreman mason",
     "Đối chiếu sản lượng trong ca", "Reconcile shift output",
     "Đội báo 65 m², biên bản có 50 m², ca sau còn bao nhiêu?",
     "Ghép nhật ký, phiếu giao việc và biên bản theo WBS, ca, vị trí, đơn vị. Tách việc chưa làm, làm lại và phần còn chờ biên bản.",
     "đội báo", "sản lượng trong ca", "nhật ký thi công", "nhật ký công trường", "khối lượng ca", "mũi thi công", "sản lượng ca", "sản lượng tổ", "shift output")
task("site_transfer_reconcile", "crew-shift-handover", "foreman formwork-worker rebar-worker site-storekeeper",
     "Chốt dụng cụ cuối ca", "Reconcile tools at shift end",
     "Tổ nhận sáu máy, trả bốn và chuyển ca một. Máy nào còn thiếu phiếu?",
     "Đối chiếu từng mã máy trên phiếu nhận, trả, chuyển ca và xác nhận bên nhận. Giữ riêng máy chưa có chứng từ cuối ca.",
     "dụng cụ cuối ca", "bàn giao dụng cụ", "phiếu nhận trả", "nhận sáu máy", "bàn giao máy", "giao nhận dụng cụ", "tool handover")
task("site_evidence_review", "reinspection-register", "site-qa-qc hse-engineer mep-installer",
     "Lập sổ hẹn kiểm tra lại", "Prepare the reinspection register",
     "Rà hồ sơ kiểm tra lại T01 đến T03, vật tư và NCR còn mở.",
     "Chốt lần kiểm, bản vẽ và điểm dừng theo ITP. Đối chiếu biên bản, phiếu vật tư, NCR và người xác nhận. Giữ các lần kiểm cũ.",
     "hồ sơ kiểm tra lại", "sổ hẹn", "kiểm tra lại", "lịch sử nghiệm thu", "tồn tại chất lượng", "NCR", "reinspection")

task("equipment_shift_review", "equipment-shift-log", "equipment-operator",
     "Kiểm nhật trình ca máy", "Check the equipment shift log",
     "Ca máy tám giờ có 18 chuyến. Đối chiếu giờ làm, giờ chờ và bảo trì.",
     "Kiểm mã máy, đồng hồ đầu và cuối, từng khoảng giờ và phiếu chuyến. Không suy ra thể tích khi thiếu phiếu xác nhận.",
     "ca máy", "giờ chờ máy", "nhật trình máy", "giờ máy", "đồng hồ máy", "equipment shift")
task("weld_history_review", "weld-traceability", "welder",
     "Truy hồ sơ mối hàn", "Trace weld inspections",
     "Tách mối hàn mới, mối sửa và các mối còn chờ kiểm theo KT-5.",
     "Lấy sơ đồ hàn, mã mối gốc, lần sửa và phiếu kiểm cùng phạm vi. Giữ nguyên lịch sử từng lần, kể cả lần chưa có kết quả.",
     "mối hàn", "nhật ký hàn", "phiếu hàn", "mối sửa", "weld history")
task("stock_movement_review", "material-transfer", "site-storekeeper",
     "Đối chiếu thẻ kho và tồn khả dụng", "Reconcile stock and available quantities",
     "Chốt thẻ kho xi măng, so số sổ với số đếm và tách hàng giữ lại.",
     "Khớp phiếu nhập, xuất, trả và chuyển theo vị trí, quy cách, lô, đơn vị. Tách phần chờ kiểm, giữ chỗ và chênh lệch kiểm kê.",
     "thẻ kho", "nhập xuất tồn", "kiểm kê", "tồn khả dụng", "tồn kho", "stock movement")

task("tender_addendum_review", "tender-addendum-review", "tender-engineer",
     "So phụ lục hồ sơ mời thầu", "Review tender addenda",
     "Phụ lục đổi chiều dài ống DN100. Kiểm giá dự thầu và các biểu còn theo bản cũ.",
     "Chốt lần phát hành, mã dòng mời thầu, quy cách, đơn vị và đơn giá. So thay đổi với từng biểu và danh mục yêu cầu.",
     "phụ lục mời thầu", "phụ lục hồ sơ mời thầu", "giá dự thầu", "bảng chào thầu", "hồ sơ dự thầu", "tender addendum")
task("procurement_delivery_review", "procurement-delivery-review", "procurement",
     "Xác định lượng cần mua và so báo giá", "Compare procurement and delivery options",
     "Cần mua thêm bao nhiêu mét ống sau khi trừ tồn và hàng về đúng hạn? So giá giao đến công trường.",
     "Xác định nhu cầu theo ngày cần, quy cách và vị trí. Ghép tồn khả dụng, lượng đã đặt đủ điều kiện và báo giá cùng cơ sở thuế, cước.",
     "cần mua", "so báo giá", "giá giao đến", "kế hoạch mua hàng", "hàng về", "procurement delivery")
task("qs_period_review", "qs-period-review", "quantity-surveyor",
     "Chốt khối lượng trong kỳ", "Review period quantities",
     "Đối chiếu khối lượng nghiệm thu kỳ này với lũy kế kỳ trước và thể tích thiết kế sàn.",
     "Kiểm bản vẽ và quy tắc đo, phạm vi từng biên bản, mốc chốt và kỳ trước. Tách khối lượng thiết kế, đã nghiệm thu và đề nghị thanh toán.",
     "khối lượng nghiệm thu kỳ", "khối lượng kỳ này", "lũy kế kỳ trước", "chốt khối lượng", "period quantities")
task("contract_period_review", "contract-period-review", "contract-claims",
     "Đối chiếu đề nghị thanh toán", "Review a contract payment application",
     "Kiểm giá trị đề nghị thanh toán sau thu hồi tạm ứng, giữ lại và phát sinh chờ duyệt.",
     "Ghép hợp đồng, phạm vi, đơn giá, bảng QS và xác nhận hai kỳ. Kiểm khấu trừ, khoản giữ lại, phát sinh và chứng từ đã chi riêng.",
     "đề nghị thanh toán", "giá trị kỳ", "thu hồi tạm ứng", "phát sinh chờ duyệt", "payment application")
task("site_advance_review", "site-advance-review", "site-accountant",
     "Chốt tạm ứng công trường", "Reconcile site advances",
     "Tạm ứng TU-08 còn bao nhiêu sau quyết toán và hoàn tiền?",
     "Khớp phiếu chi, người nhận, dự án, kỳ, chứng từ quyết toán và hoàn trả. Phân loại khoản chờ chứng từ và số chưa giải trình.",
     "tạm ứng", "quyết toán tạm ứng", "hoàn ứng", "chứng từ chi", "site advance")

task("site_shift_review", "crew-shift-handover", "site-manager",
     "Chuẩn bị giao ban đầu ca", "Prepare the shift coordination meeting",
     "Hai tổ cùng xin khu B vào một ca. Kiểm mặt bằng và việc độc lập có thể đề xuất.",
     "Xếp theo ca, mũi, vị trí và nguồn lực. Ghép xác nhận mặt bằng, máy, bàn giao tổ, QA/QC và tồn tại HSE. Chuyển xung đột cho chỉ huy trưởng.",
     "giao ban", "cùng xin khu", "xung đột mặt bằng", "kế hoạch ca", "chưa có mặt bằng", "shift coordination")
task("rfi_revision_review", "rfi-revision-review", "project-coordinator",
     "Theo dõi RFI và hồ sơ trình duyệt", "Track RFIs and submittals",
     "Rà RFI-17 đã trả lời ở R02 khi R03 đổi cao độ.",
     "Ghép mã yêu cầu, tờ, lần phát hành, phiếu chuyển và phản hồi. Giữ các ý kiến theo từng bản, tách hạn hợp đồng khỏi ngày hẹn nội bộ.",
     "theo dõi RFI", "sổ RFI", "RFI", "hồ sơ trình duyệt", "phiếu chuyển", "hạn phản hồi", "RFI register")
task("project_forecast_review", "project-forecast-review", "project-manager",
     "Dự báo chi phí hoàn thành", "Forecast final project costs",
     "So dự báo chi phí hoàn thành với ngân sách và các phát sinh chưa duyệt.",
     "Chốt gói, phiên bản và ngày báo cáo. Ghép thực tế, cam kết, chi phí còn lại và điều chỉnh theo cùng cơ sở. Để riêng số chưa được xác nhận.",
     "dự báo chi phí", "ngân sách", "chi phí hoàn thành", "chi phí còn lại", "forecast at completion", "EAC")

task("project_controls_reconcile_periods", "project-period-review", "planning-engineer", "Chốt hai tuần liên tiếp từ MS Project và Excel", "Reconcile two schedule updates from MS Project and Excel", "So hai lần chốt tiến độ W30 W31 theo TaskUID, UID thay đổi.", "Nhận hai bản chốt, BaselineID, TaskUID, WBS, BOQ, lịch, bảng chuyển mã, sản lượng, biên bản và giờ công. Khai rõ đầu vào là toàn lịch sử hay phần phát sinh. Tách sửa hồi tố khỏi việc mới.")

task("mep_airflow_reconcile", "mep-test-balance", "mep-engineer", "Đối chiếu phiếu đo cân bằng gió với thiết kế", "Balance measured airflow against design", "So phiếu đo cân bằng gió với từng cửa theo chế độ vận hành.", "Nhận bảng thiết kế, mã hệ và đầu cuối, phiếu đo, chế độ, mã thiết bị đo, ngày, căn cứ dung sai và đơn vị L/s hoặc m³/h. Nối với kết quả `mep_connection_reconcile` cùng phiên bản.")

task("shopdrawing_print_check", "shopdrawing-print-review", "shopdrawing-engineer", "Kiểm bản in thử theo từng tờ và khung nhìn", "Check shop drawing proofs by sheet and viewport", "Kiểm bản in thử PDF tờ S-05 theo tỷ lệ từng khung nhìn, chỉ ra đoạn đối chứng sai.", "Chốt tờ, trục, tầng, bản nền và RFI. Dùng kết quả `shopdrawing_package_review` rồi ghép PDF, SHA-256, trang, khổ, khung nhìn, tỷ lệ, đoạn đối chứng và phiếu đo. Tách tỷ lệ từng khung trên cùng tờ, ghi rõ trang không theo tỷ lệ.")

task("qa_test_trace", "inspection-sample-trace", "site-qa-qc", "Truy mẫu thử đến các biên bản cần kiểm lại", "Trace test samples to affected inspection records", "Phiếu thí nghiệm TN2 thay TN1 thì biên bản nào của mẫu M01 cần xem lại?", "Nhập mã mẫu, mã lô vật liệu, vị trí, tuổi mẫu theo ngày, chỉ tiêu, đơn vị, số phiếu và quan hệ thay thế. Nối với kết quả `qa_inspection_dossier` và `site_evidence_review`. Kiểm quyền dùng bản thay thế trước khi cập nhật danh sách tham chiếu.")

task("hse_roster_reconcile", "hse-shift-coverage", "hse-engineer", "Đối chiếu người dự phổ biến đầu ca và người có mặt", "Compare shift attendance with safety briefing records", "So danh sách phổ biến đầu ca với người có mặt tại khu B, chỉ ra mã chênh hai bên.", "Nhận danh sách phổ biến, bảng công, phiếu chuyển, chủ đề, ca, khu vực, thời điểm và mã người ẩn danh. Đối chiếu hai chiều, loại dòng lặp có cùng căn cứ. Không suy từ trùng họ tên hoặc ảnh điểm danh.")

task("contract_event_trace", "contract-event-trace", "contract-claims", "Truy sự kiện, thông báo và phản hồi hợp đồng", "Follow contract events, notices and responses", "Lập dòng thời gian thông báo thay đổi từ chỉ thị và biên nhận của từng sự kiện.", "Nối mã sự kiện với chỉ thị, trang nguồn, biên nhận, nhật ký, phản hồi, lịch và quy tắc thời gian do người quản lý hợp đồng cấp. Phân biệt ngày phát hành, ngày nhận và ngày ghi sổ.")

task("material_invoice_reconcile", "invoice-allocation-review", "site-accountant", "Đối chiếu hóa đơn gộp với đơn mua và phiếu nhập", "Reconcile a combined invoice with purchase orders and returns", "Ghép hóa đơn gộp hai phiếu nhập với từng dòng đơn mua, còn bao nhiêu chưa phân bổ?", "Nhận số đơn mua, mã dòng, phiếu nhập, quy cách, đơn vị, dòng hóa đơn và bảng phân bổ. Tách số tiền, khối lượng, chứng từ điều chỉnh và bằng chứng chi. Không suy đã trả từ hóa đơn.")

task("geo_water_level_review", "geotech-water-observations", "geotechnical-engineer", "Đối chiếu chuỗi quan trắc nước theo hố", "Review water level observations by borehole", "Ghép mực nước đo theo ngày với cao độ đầu ống tại từng hố và so bảng bên móng.", "Nhận mã hố và ống, cao độ điểm đọc, độ sâu đo xuống, thời điểm, đơn vị, hệ cao độ và bản thông số mà nhóm móng đang dùng. Tách khi thay đầu ống hoặc chưa có liên hệ giữa hai mốc.")

task("design_door_reconcile", "door-schedule-review", "architect", "Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê", "Reconcile door schedules, plans and elevations", "So chiều mở và kích thước cửa giữa bảng thống kê, mặt đứng và mặt bằng.", "Nhận danh mục cửa, trích mặt bằng, mặt đứng, bảng nối mã phòng, quy ước hướng nhìn, tầng, số tờ, lần sửa, loại kích thước và mm. So cùng loại kích thước, không trộn kích thước thông thủy với ô chờ.")

def supplement(tool, skill, roles, title, en, ask, first, *cues):
    if tool in TASKS or tool in SUPPLEMENTS:
        raise ValueError("DUPLICATE_COMMAND")
    SUPPLEMENTS[tool] = Task(skill, tuple("vn-" + s for s in roles.split()), title, en, ask, first,
                             tuple(normalize(c) for c in (tool, ask, *cues)))


supplement("schedule_risk", "project-controls", PC,
           "Ước lượng rủi ro trễ mốc", "Estimate milestone delay risk",
           "Tính P50, P80 và số lần trễ mốc bàn giao từ mô hình rủi ro.",
           "Đối chiếu mạng công việc, lịch, ngày chốt, phân bố thời lượng và mốc đích. Ghi số lượt mô phỏng và hạt giống để tính lại.",
           "P50", "P80", "rủi ro tiến độ", "xác suất trễ", "rủi ro trễ", "schedule risk")
supplement("schedule_optimize", "project-controls", PC,
           "Tối ưu tiến độ theo ràng buộc", "Optimize a constrained schedule",
           "Tối ưu tiến độ theo giới hạn mặt bằng, tổ đội và chi phí.",
           "Chọn mục tiêu về ngày xong, chi phí hoặc đỉnh nhân lực. Chốt mốc, lịch ca, nguồn lực và giới hạn mặt bằng. So với phương án gốc.",
           "tối ưu tiến độ", "tối ưu hóa tiến độ", "cân bằng nguồn lực", "san bằng nhân lực", "schedule optimization")
supplement("schedule_cpm", "project-controls", "planning-engineer",
           "Kiểm tra đường găng trên lịch làm việc", "Check the critical path",
           "Tính đường găng từ lịch 480 phút mỗi ngày và các quan hệ FS.",
           "Nhập bảng tiến độ bằng schedule_import, xác nhận lịch và mốc chốt. Kiểm quan hệ, số phút dự trữ và đường găng trước khi lập kế hoạch gần hạn.",
           "đường găng từ lịch", "dự trữ CPM", "critical path analysis")


task("survey_point_compare", "survey-control-review", "survey-engineer construction-surveyor",
     "Đối chiếu mốc và nền khảo sát", "Compare survey controls",
     "Rà mốc khống chế qua hai đợt đo, đợt hai thiếu hệ cao độ ở sân đông.",
     "Chốt bảng mốc, hệ tọa độ, hệ cao độ, đơn vị và đợt đo. Đối chiếu các mốc độc lập trước khi giao nền khảo sát cho thiết kế.",
     "mốc khống chế", "nền khảo sát", "đợt đo", "hệ cao độ", "mốc khảo sát", "survey control")
task("geo_sample_trace", "geotech-sample-trace", "geotechnical-engineer",
     "Truy mẫu địa chất và kết quả thí nghiệm", "Trace borehole samples and test results",
     "Truy mẫu M07 ở hai hố khoan, xác định lớp đất và bảng bị ảnh hưởng.",
     "Ghép hố khoan, khoảng sâu, mẫu, phiếu giao nhận và lần phát hành kết quả. Cô lập mã trùng trước khi dùng cho mặt cắt hay bảng chỉ tiêu.",
     "mẫu địa chất", "hố khoan", "phiếu thí nghiệm", "lớp đất", "borehole sample")
task("design_room_reconcile", "room-finish-review", "architect",
     "So mặt bằng và bảng diện tích", "Compare room schedules and floor plans",
     "Phòng P301 được tách thành hai phòng. Kiểm diện tích và mã cũ còn sót.",
     "Xác minh phạm vi, cách đo, ranh khép kín và quan hệ mã phòng qua các lần sửa. Kiểm cả mặt bằng, bảng phòng và chỉ tiêu liên quan.",
     "bảng diện tích", "diện tích phòng", "mã phòng", "tách phòng", "diện tích sàn", "room schedule")
task("design_finish_reconcile", "room-finish-review", "interior-designer",
     "Đối chiếu vật liệu hoàn thiện", "Reconcile finishes and material approvals",
     "So mã hoàn thiện trên bản vẽ P301A với phiếu vật liệu VL09.",
     "Kiểm bảng phòng, mã bề mặt, bản vẽ, phiếu duyệt và điểm chờ cơ điện. Chỉ tổng hợp các dòng rõ vật liệu và cùng đơn vị.",
     "vật liệu hoàn thiện", "mã hoàn thiện", "bảng hoàn thiện", "phiếu vật liệu", "finish schedule")
task("landscape_interface_review", "landscape-interface-review", "landscape-architect",
     "Rà vị trí cây và hạ tầng", "Check planting and utility interfaces",
     "Rà 16 hố trồng cây với tuyến hạ tầng và cao độ sân.",
     "Ghép mặt bằng cảnh quan và hạ tầng đúng hệ, lần phát hành và phạm vi. Khoanh từng hố cần kiểm, giữ riêng khối lượng đã đối chiếu.",
     "hố trồng", "hố cây", "vị trí cây", "cao độ sân", "cây xanh", "planting plan")
supplement("design_rank_layouts", "room-finish-review", "architect",
           "So phương án mặt bằng", "Compare layout alternatives",
           "Xếp hạng phương án mặt bằng theo công năng và điều kiện bắt buộc.",
           "Xác minh nhiệm vụ thiết kế, diện tích tối thiểu, yêu cầu tiếp giáp và trọng số. Loại phương án vi phạm trước khi chấm điểm.",
           "xếp hạng mặt bằng", "phương án mặt bằng", "layout ranking")

task("mep_connection_reconcile", "mep-connection-review", "mep-engineer",
     "Đối chiếu đầu nối thiết bị cơ điện", "Check equipment connections",
     "AHU-03 đổi hãng, cần kiểm lại nguồn điện, thoát nước ngưng và lỗ chờ.",
     "Ghép mã thiết bị và lần sửa với tài liệu hãng, bảng máy, sơ đồ và vị trí. So từng đầu nối và chuyển các sai khác theo bộ môn.",
     "đổi hãng", "điểm đấu nối", "đầu nối cơ điện", "thoát nước ngưng", "nguồn điện", "equipment connections")
task("revit_change_reconcile", "revit-change-reconcile", "bim-modeler",
     "So thay đổi mô hình trước và sau", "Check model changes against the ticket",
     "A17 chỉ giao sửa ba cửa. So hai bản trích để kiểm 15 cửa ngoài phạm vi.",
     "Kiểm mã mô hình, phiên bản, danh sách phần tử, cấp kiểu hay từng phần tử và đơn vị. Giữ lại các thay đổi ngoài phiếu để người dựng rà.",
     "ngoài phạm vi", "so hai bản trích", "phiếu A17", "thay đổi kiểu cửa", "model changes")
task("bim_federation_preflight", "bim-federation-preflight", "bim-coordinator",
     "Kiểm nguồn trước khi phối hợp mô hình", "Check model federation coverage",
     "Báo cáo không có va chạm nhưng thiếu mô hình ống. Rà các vấn đề chưa kiểm lại.",
     "Chốt danh mục mô hình, lần sửa, tọa độ và từng cặp bộ môn. Kiểm phạm vi trước khi dùng kết quả va chạm để cập nhật vấn đề.",
     "thiếu mô hình", "phối hợp mô hình", "phạm vi lượt phối hợp", "ma trận bộ môn", "cặp bộ môn", "federation")
task("cde_check_delivery", "bim-delivery-readiness", "bim-manager",
     "Kiểm đủ gói giao nộp theo kế hoạch", "Check planned BIM deliveries",
     "Kế hoạch tổng có ba gói. Rà gói thiếu trong kế hoạch nhóm và người chịu trách nhiệm.",
     "Ghép kế hoạch tổng, kế hoạch nhóm, BEP và ma trận trách nhiệm với bản nhận cùng bằng chứng kiểm. Giữ cả gói còn thiếu trên danh sách.",
     "gói giao nộp", "kế hoạch nhóm", "kế hoạch tổng", "hồ sơ giao nộp BIM", "delivery readiness")
supplement("design_structural_options", "structural-revision-review", "structural-engineer",
           "So cơ sở phương án kết cấu", "Compare structural option inputs",
           "So phương án kết cấu theo lưới trục, nhịp và tải đã cấp.",
           "Chốt lưới, tải, tài liệu cơ sở và điều kiện biên. Nêu rõ giả thiết và phần còn thiếu. Trình chủ trì chọn phương án để tính riêng.",
           "phương án kết cấu", "so nhịp", "structural options")
supplement("revit_propose_links", "survey-control-review", "survey-engineer bim-coordinator",
           "Xem trước liên kết theo mốc", "Preview model links from controls",
           "Lập đề xuất liên kết mô hình từ các mốc kiểm tra độc lập.",
           "Xác nhận mô hình đích, hệ tọa độ, phiên bản, phép chuyển và mốc kiểm. Chỉ tạo bản xem cục bộ, không ghi mô hình.",
           "đề xuất liên kết", "xem trước liên kết", "preview model links")
supplement("docs_propose_batch", "shopdrawing-package-review", "shopdrawing-engineer bim-manager",
           "Xem trước danh sách tờ cần xuất", "Preview a sheet export batch",
           "Lập bản xem trước đợt xuất tờ và kiểm trùng tên tệp.",
           "Ghép danh mục tờ và lần sửa với kết quả kiểm, định dạng, tên tệp và bản trích thư mục đích. Không xuất bản vẽ hay ghi đè tệp.",
           "đợt xuất tờ", "xuất tờ hàng loạt", "danh sách tờ cần xuất", "batch export")

task("permit_dossier_review", "permit-dossier-review", "permit-specialist",
     "Rà hồ sơ giấy phép và yêu cầu bổ sung", "Check permit application records",
     "Rà hồ sơ giấy phép, so diện tích trên đơn với chỉ tiêu và tờ KT-01.",
     "Xác minh thủ tục do đơn vị cung cấp theo địa bàn và ngày chốt. Kiểm đơn, chỉ tiêu, bản vẽ, ủy quyền, biên nhận và các yêu cầu bổ sung theo lần phát hành.",
     "đơn xin phép", "chỉ tiêu trên đơn", "hồ sơ cấp phép", "hồ sơ pháp lý", "permit application")
task("fm_workorder_review", "fm-workorder-review", "facility-manager",
     "Chốt phiếu bảo trì và công việc chuyển ca", "Review maintenance work orders",
     "Tổng hợp phiếu bảo trì đến hạn trong tháng, tỷ lệ đúng hạn và việc còn mở.",
     "Khớp mã tài sản, số sê-ri, vị trí, ngày lắp, hạn bảo hành, lịch và bằng chứng từng phiếu. Tách việc hoàn tất trễ, đang mở và cần xác minh.",
     "sổ bảo trì", "lịch bảo trì", "lịch bảo dưỡng", "phiếu công việc", "maintenance work orders")
supplement("cde_propose_sync", "bim-delivery-readiness", "bim-manager",
           "Xem trước thay đổi trạng thái CDE", "Preview CDE status changes",
           "So gói dự kiến đồng bộ CDE với biên nhận, quyền và bản sửa đã trích.",
           "Kiểm dự án, gói, quyền, phiên bản và lần truy xuất của bản trích. Ghi xung đột và dừng khi thiếu căn cứ. Chỉ xem trên dữ liệu cục bộ.",
           "dự kiến đồng bộ CDE", "đề xuất đồng bộ CDE", "xem trước đồng bộ", "preview CDE sync")

# A single contract can produce different trade records. Keep distinct guidance
# and previews per role while retaining one canonical name for MCP.
VARIANTS = {}


def variant(role, name, skill, title, en, ask, first, *cues):
    key = ("vn-" + role, name)
    if key in VARIANTS or key[0] not in TASKS[name].roles:
        raise ValueError("INVALID_TASK_VARIANT")
    VARIANTS[key] = Task(skill, (key[0],), title, en, ask, first,
                         TASKS[name].cues + tuple(normalize(c) for c in (ask, *cues)))


variant("foreman", "site_output_reconcile", "crew-shift-handover",
        "Tách sản lượng mới và việc sửa lại", "Separate new work and rework",
        "Tổ báo 32 m² gồm 4 m² sửa lại. Chốt sản lượng mới để giao kỹ sư.",
        "Khớp phiếu giao việc, danh sách tổ, mũi thi công và giờ công. Giữ cả phần sửa lại trong nhật ký, chỉ cộng phần mới vào sản lượng.",
        "chốt sản lượng", "sản lượng mới", "sửa lại", "làm lại", "rework")
variant("hse-engineer", "site_evidence_review", "reinspection-register",
        "Theo dõi khắc phục sau kiểm tra HSE", "Follow up on HSE findings",
        "Rà ba ghi nhận HSE, việc nào có xác nhận đóng và việc nào quá hạn?",
        "Kiểm khu vực, ca, người nhận, ảnh trước và sau, kết quả kiểm lại và xác nhận đóng. Sự cố đang diễn ra phải chuyển ngay đầu mối khẩn cấp dự án.",
        "ghi nhận HSE", "khắc phục HSE", "kiến nghị an toàn", "kiểm lại an toàn", "HSE findings", "sổ HSE")


variant("formwork-worker", "site_transfer_reconcile", "material-transfer",
        "Bàn giao bộ cốp pha", "Track formwork panels",
        "Đối chiếu 40 tấm cốp pha F2 và phiếu chuyển LC-7.",
        "Kiểm mã bộ, tấm đã lắp, chuyển đi, còn tại khu và chờ kiểm. Ghép phiếu theo bên giao và bên nhận trước khi cộng.",
        "cốp pha", "ván khuôn", "luân chuyển tấm", "formwork")
variant("mason", "site_output_reconcile", "masonry-shift-output",
        "Chốt diện tích xây, trát và sửa lại", "Reconcile masonry and plastering",
        "Tính diện tích trát mới M12 sau khi trừ ô cửa và ghi riêng phần sửa M09.",
        "Đọc phiếu đo, mã tường, ô mở và quy tắc khấu trừ. Khi thiếu quy tắc, chỉ giữ diện tích gộp. Tách phần sửa khỏi sản lượng mới.",
        "diện tích trát", "trát mới", "sản lượng xây", "phiếu xây", "masonry", "plastering")
variant("mep-installer", "site_evidence_review", "mep-installation-handover",
        "Kiểm hồ sơ lắp đặt cơ điện", "Check MEP installation records",
        "Đối chiếu tuyến ống N3 và bốn điểm điện E3 với phiếu thử.",
        "Ghép mã tuyến, vị trí, bản vẽ và phiếu thử. Giữ riêng mét ống và số điểm. Chuyển phiếu sai tuyến cho kỹ sư cơ điện và QA/QC.",
        "tuyến ống", "phiếu thử", "điểm điện", "lắp đặt cơ điện", "MEP installation")
variant("rebar-worker", "site_transfer_reconcile", "material-transfer",
        "Theo dõi thép gia công và lắp dựng", "Track rebar fabrication and installation",
        "Kiểm bó thép D5/R12. Sổ còn tám thanh, đếm được bảy.",
        "Tách thép nguyên, đã gia công và đã lắp theo mã bó, đường kính, chiều dài. Không trừ hai lần thanh đã gia công khi lắp.",
        "bó thép", "thép đã lắp", "thép gia công", "thanh thép", "rebar bundle")
variant("site-storekeeper", "site_transfer_reconcile", "material-transfer",
        "Đối chiếu phiếu điều chuyển kho", "Match warehouse transfers",
        "Ghép hai đầu phiếu chuyển kho LC-7 theo mã lô và nơi nhận.",
        "Đọc mã phiếu, kho đi, vị trí nhận, ngày giao, quy cách và số lượng. Ghép hai đầu trước khi ghi nhận biến động trong bản nháp.",
        "điều chuyển kho", "chuyển kho", "phiếu luân chuyển", "stock transfer")


variant("construction-surveyor", "survey_point_compare", "survey-control-review",
        "Kiểm tọa độ hoàn công", "Check as-built coordinates",
        "Tính chênh tọa độ hoàn công P7 và lập danh sách điểm còn thiếu số đo.",
        "Chốt bản vẽ, lưới trục, trạm đo và dung sai đã duyệt. So số đo với tọa độ thiết kế cùng hệ rồi giao danh sách cần đo lại.",
        "tọa độ hoàn công", "đo lại", "trắc đạc hoàn công", "điểm hoàn công", "as-built points")


for _row in (*RULES["positions"].values(), *RULES["crews"].values()):
    if _row["tool"] and _row["tool"] not in TASKS:
        raise ValueError("UNKNOWN_ROLE_TOOL")


def get_task(name, role_id=""):
    return VARIANTS.get((role_id, name), TASKS.get(name) or SUPPLEMENTS[name])


def for_role(role_id):
    return {k: get_task(k, role_id) for k, v in {**TASKS, **SUPPLEMENTS}.items() if not v.roles or role_id in v.roles}


# Phrases used on handover slips are often shorter than the tool titles.
# Restrict them to the role's tasks so an item code never selects a profession.
FIELD_TERMS = {
    "csi_results_compare": ("so sánh nội lực", "so nội lực", "chênh nội lực", "hai lần xuất etabs",
                            "so hai bộ kết quả", "compare analysis results"),
    "csi_model_audit": ("rà mô hình tính", "so bản vẽ và mô hình tính"),
    "site_output_reconcile": ("đội đã làm", "phần có biên bản", "trát sửa", "ghi sản lượng"),
    "site_transfer_reconcile": ("thiếu dụng cụ", "thẻ bó", "phiếu giao trả", "bao nhiêu tấm"),
    "site_evidence_review": ("xác nhận đóng", "đã lắp tuyến", "phiếu nào khớp", "hẹn tái kiểm"),
    "weld_history_review": ("mối mới", "lần hàn", "sơ đồ hàn"),
    "tender_addendum_review": ("phụ lục mới", "biểu dự thầu", "tiên lượng mời thầu"),
    "qs_period_review": ("khối lượng đã nghiệm thu kỳ", "sản lượng thanh toán"),
    "contract_period_review": ("phát sinh chưa duyệt", "đối chiếu số liệu kỳ"),
    "schedule_cpm": ("kiểm tra đường găng", "đường găng theo lịch"),
    "project_controls_report": ("từng mũi chậm", "báo cáo khối lượng và nhân lực"),
    "survey_point_compare": ("điểm độc lập", "nền địa hình", "mốc hai đợt", "giao nền thiết kế",
                             "sai lệch hoàn công", "điểm còn thiếu số đo"),
    "geo_sample_trace": ("độ ẩm của các mẫu", "nhật ký khoan", "mẫu đất", "phiếu thay thế"),
    "design_finish_reconcile": ("vật liệu trần", "vật liệu vách", "phiếu mẫu"),
    "landscape_interface_review": ("điểm tiếp giáp", "sân lát", "cao độ cảnh quan"),
    "mep_connection_reconcile": ("miệng gió", "bảng đầu cuối", "đầu cấp điện"),
    "revit_change_reconcile": ("giữa hai bản trích", "phiếu chỉnh sửa", "so thay đổi"),
    "bim_federation_preflight": ("tổng hợp mô hình", "phạm vi lượt phối hợp", "mô hình liên bộ môn"),
    "cde_check_delivery": ("danh mục giao nộp", "kế hoạch giao nộp", "tệp thực nhận"),
    "bim_rule_pack_review": ("bộ quy tắc", "tham số nào sai", "thuộc tính thiếu", "quy tắc thuộc tính"),
    "bim_requirements_trace": ("yêu cầu thông tin BIM", "bằng chứng giao nộp", "dùng mô hình vào việc gì"),
    "shopdrawing_package_review": ("triển khai tờ", "tờ nào trước", "bản vẽ trình duyệt"),
    "permit_dossier_review": ("hồ sơ giấy phép", "trên đơn và bản vẽ", "phiếu yêu cầu bổ sung"),
    "fm_workorder_review": ("phiếu bảo trì", "kế hoạch bảo dưỡng"),
}
FIELD_CUES = {name: tuple(normalize(s) for s in terms) for name, terms in FIELD_TERMS.items()}


def select(text, role_id):
    """Choose the most specific evidence task. The caller handles live work separately."""
    def has(*terms):
        return any(" " + t + " " in text for t in terms)

    for name in (*TASKS, *SUPPLEMENTS):
        if has(normalize(name)):
            return name
    # Requests for a specific preview or simulation outrank a broad trade or
    # reporting term in the same question, e.g. "đợt xuất tờ shopdrawing".
    for name, task in SUPPLEMENTS.items():
        if role_id in task.roles and any(has(c) and not has("khong " + c) for c in task.cues):
            return name
    if has("shopdrawing", "shop drawing", "shop drawings", "lam shop", "trien khai shop"):
        if has("revit", "rvt", "mep", "mat cat", "trinh duyet", "rfi", "bo to", "bo ban ve"):
            return "shopdrawing_package_review"
        if role_id == "vn-shopdrawing-engineer" and has("kiem", "ra", "lap", "trinh", "trien khai") and not has("dxf", "cad", "autocad"):
            return "shopdrawing_package_review"
    if role_id in TASKS["project_controls_report"].roles and has("tien do", "progress"):
        if has("nhan luc", "nhan cong", "manpower") and has("khoi luong", "san luong", "quantities"):
            return "project_controls_report"
        if has("tracking", "theo doi") and has("ms project", "excel", "qlda", "kiem soat du an"):
            return "project_schedule_import"
    combined = professional_cues.current(text, role_id or "")
    if combined and role_id in TASKS[combined].roles:
        return combined
    picks = [(len(cue), name) for name, item in for_role(role_id).items()
             for cue in (*item.cues, *FIELD_CUES.get(name, ())) if has(cue) and not has("khong " + cue)
             # An NCR can also be an attachment to the original ITP dossier.
             if not (cue == "ncr" and has("nghiem thu"))]
    if picks:
        return max(picks)[1]
    if role_id == "vn-structural-engineer" and has("etabs", "sap2000", "csibridge", "csi", "safe"):
        return "csi_tables_import"
    return None
