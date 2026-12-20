---
name: inspection-sample-trace
description: "Dùng khi thí nghiệm viên vật liệu cần truy mẫu thí nghiệm, phiếu thay thế, đúng lô, tuổi mẫu và biên bản phải rà lại."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Truy mẫu thử đến các biên bản cần kiểm lại

**Vị trí phụ trách** — [Thí nghiệm viên vật liệu](../vn-materials-technician/SKILL.md). QA/QC nhà thầu nhận danh sách biên bản cần đối chiếu.

> Phiếu thí nghiệm TN2 thay TN1 thì biên bản nào của mẫu M01 cần xem lại?

Nhập mã mẫu, mã lô vật liệu, vị trí, tuổi mẫu theo ngày, chỉ tiêu, đơn vị, số phiếu và quan hệ thay thế. Nối với kết quả `qa_inspection_dossier` và `site_evidence_review`. Kiểm quyền dùng bản thay thế trước khi cập nhật danh sách tham chiếu.

Gọi `qa_test_trace` với `source_id` trỏ bản kê `review-r03-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `samples`, `tests`, `citations`.

M01 ở tuổi 28 ngày có TN1 29,8 MPa, TN2 30,4 MPa. Báo chênh +0,6 MPa và đúng hai biên bản dẫn TN1. Phiếu khác lô, khác tuổi hoặc thiếu xác nhận thay thế phải tách riêng. Không kết luận chất lượng từ chênh lệch.

Giao sổ mẫu, lịch sử phiếu và danh sách biên bản cần xem lại cho phòng thí nghiệm, trưởng QA/QC và tư vấn giám sát. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
