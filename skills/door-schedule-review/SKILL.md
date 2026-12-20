---
name: door-schedule-review
description: "Dùng để đối chiếu chiều mở và kích thước cửa giữa bảng thống kê, mặt bằng, mặt đứng và kết quả đo theo phòng, tầng, tờ và hướng nhìn."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Đồng bộ cửa giữa mặt bằng, mặt đứng và bảng thống kê

> So chiều mở và kích thước cửa giữa bảng thống kê, mặt đứng và mặt bằng.

Nhận danh mục cửa, trích mặt bằng, mặt đứng, bảng nối mã phòng, quy ước hướng nhìn, tầng, số tờ, lần sửa, loại kích thước và mm. So cùng loại kích thước, không trộn kích thước thông thủy với ô chờ.

Gọi `design_door_reconcile` với `source_id` trỏ bản kê `review-r24-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `room_aliases`, `epochs`, `door_register`, `plans`, `elevations`, `orientations`, `measurements`.

Ba cửa, một cửa đổi chiều chưa đồng bộ, một cửa ghi 850 thay cho 900 mm, một cửa khớp. Báo riêng hai cửa, chênh kích thước −50 mm. Thiếu hướng nhìn thì chưa kết luận cửa mở ngược.

Giao bảng sai khác và danh mục tờ, phòng phải rà cho chủ trì kiến trúc, nội thất, cơ điện và nhóm triển khai. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
