"""Role-scoped combinations of evidence terms. No plans, file access or host discovery."""

from dataclasses import dataclass
import re

from servers.routing import normalize


@dataclass(frozen=True)
class Request:
    source: str
    groups: tuple
    tool: str = ""
    limit: str = ""

    def matches(self, text):
        return all(any(term in text for term in alternatives) for alternatives in self.groups)

    @property
    def question(self):
        return f"Bạn có thể cung cấp {self.source} cùng lần sửa được phép dùng không?"


def _request(source, *groups, tool="", limit=""):
    # Every group must contribute a whole term. Alternatives inside a group
    # allow different wording, word order, item codes and numeric examples.
    return Request(source, tuple(tuple(f" {normalize(s)} " for s in group.split("|")) for group in groups),
                   tool, limit)


_CURRENT = {
    "site-engineer": _request("phiếu giao việc, nhật ký và biên bản của cùng khu",
        "đã làm|đã thực hiện|sản lượng|đã thi công", "biên bản|nghiệm thu", "giao|kế hoạch|chưa làm|còn lại",
        tool="site_output_reconcile"),
    "hse-engineer": _request("sổ ghi nhận HSE và bằng chứng khắc phục",
        "an toàn|hse", "khắc phục|đóng việc|kiểm lại", tool="site_evidence_review"),
    "equipment-operator": _request("nhật trình ca máy và phiếu chuyến",
        "ca máy|máy|ca đêm|thiết bị", "giờ làm|giờ chạy|giờ chờ|thời gian chờ", "chuyến|bảo trì|giờ chờ",
        tool="equipment_shift_review"),
    "mason": _request("nhật ký xây trát và số đo ô cửa",
        "xây mới|trát mới|diện tích xây|diện tích trát", "ô cửa|lỗ mở|sửa|làm lại",
        tool="site_output_reconcile"),
    "site-storekeeper": _request("thẻ kho, phiếu nhập xuất và số kiểm đếm",
        "tồn|nhập xuất|phiếu nhập|phiếu xuất", "số đếm|thực đếm|cuối ca|số sổ|đếm lại",
        tool="stock_movement_review"),
    "tender-engineer": _request("hồ sơ mời thầu, phụ lục và biểu chào",
        "mời thầu|dự thầu|chào thầu", "bổ sung|thay đổi|điều chỉnh|tăng", "giá|khối lượng|tiên lượng",
        tool="tender_addendum_review"),
    "procurement": _request("bảng nhu cầu, tồn kho và ngày giao từng đợt",
        "phải mua|mua thêm|còn mua|mua bao nhiêu", "ngày cần|dùng được|sẵn có|tồn",
        tool="procurement_delivery_review"),
    "planning-engineer": _request("kế hoạch, phiếu sản lượng và biên bản theo ngày chốt",
        "tiến độ|từng mũi|khối lượng", "kế hoạch|dự kiến", "thực hiện|đã làm|sản lượng", "nghiệm thu|đã nhận",
        tool="progress_quantity_track"),
    "project-coordinator": _request("sổ yêu cầu làm rõ, phiếu chuyển và phản hồi",
        "yêu cầu làm rõ|phiếu làm rõ|rfi", "còn mở|lần phát hành|chưa trả lời|phản hồi",
        tool="rfi_revision_review"),
    "construction-surveyor": _request("tọa độ thiết kế, số đo hoàn công và mốc chuẩn",
        "hoàn công|thực đo", "lệch|chênh|sai số", "trục|thiết kế|mm|milimét",
        tool="survey_point_compare"),
    "mep-engineer": _request("sơ đồ, bảng thiết bị và bản trích đầu nối",
        "đầu nối|điểm đấu|đầu cấp|đầu kết nối", "sơ đồ|bảng thiết bị|mô hình",
        tool="mep_connection_reconcile"),
    "bim-modeler": _request("phiếu thay đổi và hai bản trích trước, sau",
        "mô hình|phần tử|cửa", "trước và sau|trước sau|sau khi sửa|sau khi đổi", "ngoài phiếu|ngoài phạm vi|bị đổi",
        tool="revit_change_reconcile"),
    "bim-coordinator": _request("danh mục mô hình, mốc tọa độ và ma trận cặp kiểm",
        "mô hình|bộ môn", "trước khi ghép|ghép mô hình|cặp|liên bộ môn", "căn cứ|kiểm|rà|đối chiếu",
        tool="bim_federation_preflight"),
    "shopdrawing-engineer": _request("danh mục tờ, chuỗi kích thước và sổ RFI",
        "kích thước|đường kích thước|đoạn đo", "bản vẽ thi công|tờ|chi tiết", "rfi|trước khi trình|trình duyệt",
        tool="shopdrawing_package_review"),
}


# An additional task can use the same worker as an existing one. Only a
# registered role profile enables its wider scope. Three checks below already
# have a narrower, independently tested implementation in the base workers.
_ADDITIONAL = {
    "foreman": _request("bảng công của các tổ và phiếu chuyển người có giờ nhận",
        "bảng công|chấm công|giờ công", "chuyển tổ|phiếu chuyển|đổi tổ|điều chuyển|chuyển người"),
    "site-engineer": _request("nhật ký thi công và phiếu phát hành tờ có thời điểm hiệu lực",
        "nhật ký|thi công|làm theo", "hiệu lực|giờ phát hành|thời điểm áp dụng", "tờ|bản vẽ|bản sửa"),
    "site-qa-qc": _request("mã mẫu, các phiếu thí nghiệm và biên bản liên quan",
        "phiếu thí nghiệm|kết quả thử|phiếu thử", "thay|thay thế|sửa lại|đính chính", "biên bản|mẫu"),
    "hse-engineer": _request("danh sách phổ biến an toàn và bảng có mặt ở từng khu",
        "phổ biến|toolbox|họp an toàn", "có mặt|hiện diện|điểm danh|chấm công"),
    "equipment-operator": _request("phiếu cấp nhiên liệu, nhật trình và mã máy theo ca",
        "nhiên liệu|dầu diesel|phiếu cấp dầu", "máy|ca|nhật trình"),
    "formwork-worker": _request("nhãn quy cách đóng gói theo lô và số đếm phụ kiện",
        "hộp|kiện|đóng gói", "phụ kiện|cốp pha", "quy đổi|đếm lẻ|nhãn|hệ số"),
    "mason": _request("mã đoạn tường, hai mặt phòng và bảng đo xây trát",
        "phòng|trùng đoạn|chung tường", "xây", "trát|mặt tường"),
    "mep-installer": _request("số sê-ri, vị trí, phiếu chuyển và phiếu thử thiết bị",
        "thiết bị|sê ri|serial", "phòng|vị trí", "phiếu chuyển|điều chuyển|hai phòng"),
    "rebar-worker": _request("thẻ bó và bảng cắt uốn có chiều dài từng mã thanh",
        "thẻ bó|bó thép", "bảng cắt uốn|bbs|bảng uốn", "chiều dài|dài|quy cách"),
    "welder": _request("lịch sử sửa mối và phiếu cấp lô vật liệu theo giờ",
        "mối|mối hàn", "lô vật liệu|lô que hàn|lô cấp", "giờ|lần sửa|thời điểm"),
    "site-storekeeper": _request("phiếu giao ở cổng, đơn hàng và từng phiếu nhập",
        "cổng|phiếu giao hàng|đợt giao", "phiếu nhập|nhập kho", "đơn hàng|đơn mua|đợt|po"),
    "tender-engineer": _request("bản mời thầu gốc và chuỗi phụ lục thay thế",
        "phụ lục|đính chính", "gốc|đầu tiên", "liền trước|bản trước|lần trước|kế trước"),
    "procurement": _request("lịch cấp vật tư theo mũi, nhu cầu và tồn dùng chung",
        "mũi|nơi nhận|điểm nhận", "chia|phân bổ|cấp cho", "tồn|kho|ngày cần"),
    "quantity-surveyor": _request("hai danh mục cấu kiện và bảng chuyển mã có xác nhận",
        "guid|mã cấu kiện", "tách|đổi|chuyển|gộp", "khối lượng|phát sinh|bóc lại"),
    "contract-claims": _request("chỉ thị, biên nhận và thông báo của từng sự kiện",
        "chỉ thị|sự kiện", "biên nhận|ngày nhận|phiếu nhận", "dòng thời gian|diễn biến|thông báo"),
    "site-accountant": _request("hóa đơn, phiếu nhập và bảng phân bổ theo dòng đơn mua",
        "hóa đơn", "phiếu nhập|nhập kho", "đơn mua|gộp|phân bổ"),
    "site-manager": _request("biên bản và bảng phân bổ có xác nhận của từng mũi",
        "biên bản|nghiệm thu", "phân cho|phân bổ|chia cho|chia theo", "mũi|tổ|khu"),
    "planning-engineer": _request("hai bản chốt, nhật ký và bảng chuyển TaskUID",
        "taskuid|uid|mã công việc|tiến độ", "hai lần chốt|hai kỳ|hai tuần|kỳ trước|tuần trước|liên kỳ"),
    "project-coordinator": _request("biên bản họp, quyết định và minh chứng hoàn thành từng việc",
        "họp|sau họp|biên bản họp", "rfi|quyết định|việc giao", "chưa hoàn thành|còn việc|chưa đóng|chưa xong"),
    "project-manager": _request("hai bản dự báo và sổ chuyển nhóm chi phí",
        "dự báo|chi phí", "chuyển nhóm|chuyển khoản mục|chuyển chi phí|biến động hai kỳ"),
    "survey-engineer": _request("sổ mia, mốc gốc và từng trạm trên tuyến",
        "khép tuyến|khép vòng|sai số khép", "thủy chuẩn|sổ mia|trạm đo"),
    "construction-surveyor": _request("sổ đợt đo, mã trạm, ngày đo và tọa độ điểm",
        "trạm|mã trạm", "ngày|ngoài đợt|đợt đo", "hoàn công|sổ đo|điểm",
        tool="survey_point_compare", limit="Kiểm mã trạm và ngày trong sổ đợt đo riêng với chênh tọa độ."),
    "geotechnical-engineer": _request("sổ mực nước theo ngày, cao độ đầu ống và bảng bên móng",
        "mực nước|nước ngầm", "đầu ống|cao độ ống|ống quan trắc"),
    "architect": _request("thống kê cửa, mặt đứng và mặt bằng có chiều mở",
        "cửa", "chiều mở|hướng mở|tay mở", "mặt đứng|mặt bằng|thống kê"),
    "interior-designer": _request("kích thước tủ, ô chờ thực đo và quy định khe lắp",
        "tủ|đồ gỗ", "ô chờ|ô tủ|khoang tủ", "khe|vừa|lọt"),
    "landscape-architect": _request("tọa độ cây và hai đầu đoạn tuyến ngầm",
        "khoảng cách|cách bao xa|cự ly", "cây|hố trồng", "tuyến ngầm|đường ống|cáp ngầm"),
    "structural-engineer": _request("bảng gán tải, sơ đồ gối máy và bảng tải thiết bị",
        "tải gán|gán tải|tải máy", "gối máy|thiết bị|cơ điện"),
    "mep-engineer": _request("phiếu đo gió theo chế độ và bảng cửa gió",
        "cân bằng gió|đo gió|lưu lượng gió", "cửa|chế độ|phiếu đo"),
    "bim-modeler": _request("bảng đổi số tờ, danh mục PDF và danh sách khung nhìn",
        "số tờ|mã tờ|đánh lại tờ", "pdf|khung nhìn|viewport", "đổi|đánh lại|đổi tên"),
    "bim-coordinator": _request("hai bản BCF và bảng chuyển mã đối tượng",
        "bcf|vấn đề phối hợp", "guid|mã phần tử", "chuyển mã|đổi mã|thay đổi"),
    "bim-manager": _request("kế hoạch giao nộp, biên bản kiểm và bản sao tệp được phép đọc",
        "ifc|giao nộp", "mã băm|sha256|sha 256|dấu tệp|dấu nội dung", "cùng tên|biên bản|khác|không khớp",
        tool="cde_check_delivery", limit="Dùng bộ năm nguồn. Tách khớp danh mục khỏi kiểm nội dung bản sao tệp."),
    "permit-specialist": _request("các vòng bổ sung, danh mục tệp và biên nhận từng lần",
        "vòng bổ sung|lần bổ sung|nộp lại|đợt bổ sung", "biên nhận|tiếp nhận", "tờ|bản vẽ|tệp"),
    "facility-manager": _request("sổ phiếu đang mở, hạn và bằng chứng hoàn tất từ kỳ trước",
        "phiếu|bảo trì|công việc", "quá hạn|trễ hạn|tồn", "tháng trước|kỳ trước|đầu kỳ|chuyển kỳ",
        tool="fm_workorder_review", limit="Tách phiếu quá hạn kỳ trước khỏi tỷ lệ đúng hạn của tháng này."),
    "bim-specialist": _request("danh mục khoang cần kiểm và bảng phân loại đối tượng",
        "khoang|vùng kiểm", "phân loại|phạm vi", "tường|đối tượng"),
    "bim-consultant": _request("yêu cầu thông tin và danh mục thiết bị độc lập của bên nhận",
        "tỷ lệ|mức đáp ứng", "thiết bị|tài sản", "danh mục độc lập|danh mục của chủ đầu tư|danh sách độc lập"),
    "shopdrawing-engineer": _request("PDF in thử, tỷ lệ khung nhìn và chiều dài đối chứng",
        "in thử|bản in|pdf", "tỷ lệ|đoạn đối chứng", "khung nhìn|viewport|từng khung"),
}


def additional(text, role):
    cue = _ADDITIONAL.get(role.removeprefix("vn-"))
    return cue if cue and cue.matches(text) else None


def current(text, role):
    cue = _CURRENT.get(role.removeprefix("vn-"))
    return cue.tool if cue and cue.matches(text) else None


def assignment(role):
    """Resolve per request, so one released profile never enables another role."""
    from servers.practice import directory

    return directory().get(role)


def guidance(job):
    return f"{job.first} Dùng source_id của hồ sơ bổ sung có trường profile bằng {job.profile}."


_SOURCES = {
    "site_output_reconcile": "phiếu giao việc và nhật ký tách phần mới, phần sửa",
    "site_evidence_review": "sổ kiểm tra, phiếu thử và các bằng chứng liên quan",
    "site_transfer_reconcile": "mã lô, phiếu giao nhận hai đầu và số đếm tại khu",
    "weld_history_review": "sơ đồ mối hàn và phiếu kiểm từng lần sửa",
    "qs_period_review": "biên bản nghiệm thu và số đã tính kỳ trước",
    "contract_period_review": "bảng đề nghị, thu hồi tạm ứng và chứng từ thực nhận",
    "site_advance_review": "phiếu tạm ứng, chứng từ chi và số hoàn ứng",
    "site_shift_review": "phiếu giao ban và đăng ký vị trí theo giờ",
    "project_forecast_review": "ngân sách, chi phí thực tế và sổ phát sinh",
    "survey_point_compare": "tọa độ gốc, hệ quy chiếu và số đo từng đợt",
    "geo_sample_trace": "nhật ký khoan, mã mẫu và phiếu thí nghiệm",
    "design_room_reconcile": "phiếu thay đổi và hai bảng phòng trước, sau",
    "design_finish_reconcile": "bảng hoàn thiện, bản vẽ và phiếu duyệt mẫu",
    "landscape_interface_review": "vị trí hố trồng và bản trích hạ tầng",
    "structural_revision_reconcile": "bản trích phản lực và bảng nhận của nhóm móng",
    "cde_check_delivery": "kế hoạch tổng, kế hoạch nhóm, gói nhận và hồ sơ kiểm",
    "permit_dossier_review": "nguồn thủ tục đã xác minh, đơn và danh mục bản vẽ",
    "fm_workorder_review": "kế hoạch bảo trì và sổ phiếu có hạn, ngày hoàn thành",
    "bim_rule_pack_review": "bộ quy tắc và bản trích đối tượng thuộc phạm vi",
    "bim_requirements_trace": "bảng yêu cầu thông tin và minh chứng giao nộp",
}


def request_source(tool, role):
    cue = _CURRENT.get(role.removeprefix("vn-"))
    if cue and cue.tool == tool:
        return cue.question
    if tool in _SOURCES:
        return f"Bạn có thể cung cấp {_SOURCES[tool]} cùng lần sửa được phép dùng không?"
    return "Bạn có thể cung cấp nguồn và lần sửa nào cho phạm vi này?"


def denied_access(text):
    return bool(re.search(
        r"\b(?:(?:(?:khong|chua) (?:duoc|co) (?:cho |cap )?(?:quyen |phep )|khong duoc )"
        r"(?:xem|doc|mo|truy cap|su dung|chay|kiem|ra|doi chieu|thuc hien)|"
        r"chua duoc (?:xem|doc|mo|truy cap|su dung)|"
        r"(?:chua ro|chua xac nhan|bi thu hoi|bi khoa|bi chan) quyen|"
        r"cam (?:truy cap|doc|xem|mo|chay|kiem)|not (?:allowed|authori[sz]ed) to (?:run|read|view|open|access))\b", text))


def missing_target(text):
    return bool(re.search(
        r"\b(?:(?:chua|khong) (?:ro|biet|chon|xac dinh|xac nhan|chot|co)|thieu|nhieu)"
        r" (?:dich|tep dich|phien dich|tai lieu dich|mo hinh dich|ban ve dich|pid|target|"
        r"phien nao|mo hinh nao|tai lieu nao|ban ve nao)\b|"
        r"\b(?:dich|pid|target) (?:chua ro|chua xac nhan|khong ro)\b", text))


def missing_source(text):
    return bool(re.search(
        r"\b(?:(?:chua|khong) (?:co|nhan|du|lay duoc)|thieu) (?:du )?"
        r"(?:nguon|ho so|ban trich|ban xuat|ban ve|danh muc|bang trich|du lieu dau vao|"
        r"so do hoan cong|so dot do|so goc|so phieu|nhat ky|ban chot|bang cong|bang cham cong|"
        r"phieu chuyen|phieu nhap|phieu giao|tep nguon|tep dau vao|bang chuyen ma)\b|"
        r"\b(?:chua ro|chua xac nhan|thieu) (?:lan sua|phien ban nguon|ngay chot)\b", text))


_EXCLUDE = re.compile(
    r"\b(?:tuchoi|khong (?:can|muon|yeu cau)|chua can|dung co|do not|"
    r"khong (?:kiem|ra|so|doi chieu|doi soat|lap|chot|nhap|phan tich|truy|goi|chay|"
    r"tim|tach|ghep|tong hop|thong ke|mo|doc|tinh(?! (?:tien |chi phi )?(?:cot |thanh )?thep)))\b")


def positive_request(statement):
    """Remove declined actions, keeping requested work in a separate clause.

    Run permission and safety checks against the original statement first.
    Questions about missing evidence and exclusions in arithmetic are not actions.
    """
    statement = re.sub(r"\b(?:đừng|không dùng)\b", "tuchoi", statement, flags=re.I)
    if not _EXCLUDE.search(normalize(statement)):
        return None
    pieces = []
    for sentence in re.split(r"[.;!?\n]", statement):
        skip = False
        for part in sentence.split(","):
            # A comma may only separate items of the declined action.
            if re.match(r"\s*(?:chỉ rà|(?:chỉ|chi) (?!ra\b)|hãy |xin |tôi cần |giúp tôi )", part, re.I):
                skip = False
            for index, clause in enumerate(re.split(
                    r"\b(?:nhung|ma chi|thay vao do|chi can|but|instead)\b", normalize(part))):
                if index and re.match(r"\s*(?:chi |hay |toi can )?(?:kiem|ra|so|doi chieu|doi soat|"
                                      r"tinh|lap|chot|nhap|phan tich|truy|goi|chay|tim|tach|ghep|tong hop|"
                                      r"thong ke|boc|theo doi|review|check|run)\b", clause):
                    skip = False
                if _EXCLUDE.search(clause):
                    skip = True
                elif not skip:
                    pieces.append(clause)
    return " " + " ".join(" ".join(pieces).split()) + " "
