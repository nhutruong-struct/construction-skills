---
name: hse-shift-coverage
description: "Dùng để so danh sách phổ biến an toàn đầu ca với bảng công, phiếu chuyển tổ và xác nhận bổ sung theo khu vực."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Đối chiếu người dự phổ biến đầu ca và người có mặt

> So danh sách phổ biến đầu ca với người có mặt tại khu B, chỉ ra mã chênh hai bên.

Nhận danh sách phổ biến, bảng công, phiếu chuyển, chủ đề, ca, khu vực, thời điểm và mã người ẩn danh. Đối chiếu hai chiều, loại dòng lặp có cùng căn cứ. Không suy từ trùng họ tên hoặc ảnh điểm danh.

Gọi `hse_roster_reconcile` với `source_id` trỏ bản kê `review-r04-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `labor`, `shifts`, `transfers`, `briefings`, `handoffs`.

16 dòng có 1 dòng lặp còn 15 người. Bảng công có 15 người, hai bên chung 14. Phải liệt kê 1 mã chỉ có ở mỗi bên. Người chuyển tổ sau giờ phổ biến cần kiểm căn cứ theo thời điểm.

Giao bảng chênh lệch và phiếu cần bổ sung cho cán bộ HSE và đội trưởng. Kết quả chỉ phục vụ rà hồ sơ, không cấp phép làm việc. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
