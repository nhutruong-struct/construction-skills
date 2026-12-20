---
name: mep-test-balance
description: "Dùng để đối chiếu lưu lượng đo tại từng cửa gió với thiết kế, chế độ và dung sai đã được cấp cho đúng hệ thống."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Đối chiếu phiếu đo cân bằng gió với thiết kế

**Vị trí phụ trách** — [Kỹ sư chạy thử và nghiệm thu vận hành hệ thống](../vn-commissioning-engineer/SKILL.md). Kỹ sư thiết kế xác minh dữ liệu thiết kế đúng chế độ.

> So phiếu đo cân bằng gió với từng cửa theo chế độ vận hành.

Nhận bảng thiết kế, mã hệ và đầu cuối, phiếu đo, chế độ, mã thiết bị đo, ngày, căn cứ dung sai và đơn vị L/s hoặc m³/h. Nối với kết quả `mep_connection_reconcile` cùng phiên bản.

Gọi `mep_airflow_reconcile` với `source_id` trỏ bản kê `review-r28-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `design`, `readings`, `tolerances`, `connections`.

Hai điểm yêu cầu 100 L/s mỗi điểm, đo 94 và 106 L/s. Tổng 200 L/s khớp nhưng cả hai lệch 6 L/s so với ngưỡng mẫu ±5 L/s. Phiếu thiếu chế độ phải tách riêng, không lấy trung bình.

Giao bảng đo từng điểm, tổng từng nhánh và danh sách cần kiểm lại cho chủ trì thông gió và QA/QC cơ điện. Đây là rà phiếu, không điều chỉnh thiết bị. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
