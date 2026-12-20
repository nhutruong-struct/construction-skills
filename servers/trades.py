"""Trusted, read-only construction workers. Skill manifests cannot register Python code."""
from dataclasses import dataclass
from importlib import import_module


@dataclass(frozen=True)
class Trade:
    code: str
    name: str
    domain: str
    title: str
    roles: tuple[str, ...]
    ask: str
    inputs: str
    check: str
    extension: str

    @property
    def slug(self):
        return self.name.replace("_", "-")


TRADES = (
    Trade("A", "cad_shopdrawing", "cad", "Bản vẽ thi công CAD",
          ("vn-architect", "vn-site-engineer", "vn-interior-designer", "vn-structural-engineer"),
          "Lập bản vẽ triển khai thi công (shop drawing) từ dữ liệu trích xuất của AutoCAD. Kiểm tra chuỗi kích thước và tỷ lệ trước khi xuất DXF.",
          "Đường bao tạo bởi các đoạn LINE, kích thước tính bằng mm, mốc đo độc lập, dung sai, khổ giấy và tỷ lệ.",
          "So từng đoạn với mốc đo, kiểm tổng và phần nằm ngoài khung.", "dxf"),
    Trade("B", "revit_model_package", "revit", "Family và tờ bản vẽ Revit",
          ("vn-bim-modeler", "vn-mep-engineer", "vn-structural-engineer", "vn-architect"),
          "Rà soát mô hình Revit từ dữ liệu trích xuất về Family và tờ bản vẽ (sheet). Liệt kê riêng các thay đổi loại cấu kiện (Type) cần kiểm tra.",
          "Family, Type, phần tử, giá trị tham số hiện tại và đề xuất, khung nhìn và khung tên bản vẽ.",
          "Trước khi sửa mô hình, kiểm tra các phần tử bị ảnh hưởng khi đổi Type, số hiệu bản vẽ bị trùng và các khung nhìn chồng lên nhau.", "xlsx"),
    Trade("C", "clash_bcf_review", "coordination", "Va chạm và BCF",
          ("vn-bim-coordinator", "vn-bim-manager", "vn-mep-engineer"),
          "Đối chiếu kết quả kiểm tra va chạm từ bản xuất Navisworks với sổ theo dõi BCF. Phân biệt các vấn đề mới với những vấn đề cần kiểm tra lại.",
          "Cặp phần tử, tầng, hệ, khoảng cách đã quy về mm, dung sai và sổ vấn đề kỳ trước.",
          "Xác minh phạm vi chạy lại. Không đóng vấn đề chỉ vì cặp phần tử vắng mặt.", "bcfzip"),
    Trade("D", "qs_wall_boq", "qto", "Khối lượng tường",
          ("vn-quantity-surveyor", "vn-tender-engineer", "vn-site-engineer"),
          "Đo bóc khối lượng tường từ bản trích số đo. Khấu trừ lỗ mở theo quy định của dự án và đối chiếu với BOQ kỳ trước.",
          "Số đo tường và lỗ mở theo mm, quy tắc trừ, mã BOQ, đơn vị và kỳ đối chiếu.",
          "Tính tay một dòng để kiểm tra, tách riêng diện tích (m²) và thể tích (m³), rồi rà soát các tường chưa có mã.", "xlsx"),
    Trade("E", "qa_inspection_dossier", "docs", "Hồ sơ nghiệm thu",
          ("vn-site-qa-qc", "vn-site-engineer", "vn-site-manager"),
          "Kiểm tra hồ sơ nghiệm thu theo bản trích kế hoạch kiểm tra và nghiệm thu (ITP). Đối chiếu hồ sơ minh chứng, báo cáo không phù hợp (NCR) và các điểm dừng.",
          "Lô nghiệm thu, phiên bản ITP, hồ sơ kèm theo, phép đo, điểm dừng và sổ NCR.",
          "Phân công người xử lý từng vấn đề còn tồn đọng. Biên bản vẫn là bản nháp chưa ký.", "xlsx"),
    Trade("F", "planning_lookahead", "schedule", "Tiến độ ngắn hạn",
          ("vn-planning-engineer", "vn-project-manager", "vn-site-manager", "vn-project-coordinator"),
          "Lập tiến độ ngắn hạn từ dữ liệu trích xuất của bảng tiến độ. So sánh dự báo với kế hoạch ban đầu và nêu những vướng mắc ảnh hưởng đến đường găng.",
          "WBS, lịch làm việc và ngày nghỉ, quan hệ FS, ngày chốt, thực tế và thời lượng còn lại.",
          "Rà các nhánh găng và ngày nghỉ. Xác nhận với người lập tiến độ trước khi cập nhật.", "xlsx"),
)
BY_NAME = {t.name: t for t in TRADES}
NAMES = frozenset(BY_NAME)


def worker(name):
    return import_module("servers." + BY_NAME[name].name)


def definitions():
    for item in TRADES:
        spec = worker(item.name).spec()
        if spec["name"] != item.name:
            raise ValueError("TRADE_CONTRACT_MISMATCH")
        yield dict(spec, domain=item.domain, phase=1, effect="read", strict=True)


def matches(text):
    """Task cues in normalized, space-padded Vietnamese. A job title alone is insufficient."""
    def has(*terms):
        return any(f" {s} " in text for s in terms)
    flags = (
        has("shopdrawing", "shop drawing", "chuoi kich thuoc"),
        has("goi dung revit", "goi mo hinh revit") or
        (has("family", "type", "viewport") and has("sheet", "khung to")),
        has("doi soat clash", "ra clash", "doi soat va cham") or
        (has("clash", "va cham", "clearance") and has("bcf", "issue", "ket qua")),
        has("tuong", "tuong xay") and has("do boc", "boc tach", "boc khoi luong", "boq", "tru lo mo"),
        has("ho so nghiem thu", "bien ban nghiem thu", "nghiem thu") and has("itp", "ncr", "diem dung"),
        has("lookahead", "look ahead", "tien do ngan han") or
        (has("tien do", "duong gang", "cpm") and has("du bao", "ngay chot", "baseline")),
    )
    return [t for t, active in zip(TRADES, flags, strict=True) if active]
