---
name: project-period-review
description: "Dùng khi cần đối chiếu hai lần chốt tiến độ từ MS Project và Excel, chuyển TaskUID, tách phát sinh, điều chỉnh hồi tố và lũy kế."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  locale: vi-VN
---

# Chốt hai tuần liên tiếp từ MS Project và Excel

> So hai lần chốt tiến độ W30 W31 theo TaskUID, UID thay đổi.

Nhận hai bản chốt, BaselineID, TaskUID, WBS, BOQ, lịch, bảng chuyển mã, sản lượng, biên bản và giờ công. Khai rõ đầu vào là toàn lịch sử hay phần phát sinh. Tách sửa hồi tố khỏi việc mới.

Gọi `project_controls_reconcile_periods` với `source_id` trỏ bản kê `review-r18-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `periods`, `tasks`, `uid_map`, `hours`, `plan`, `diary`, `acceptance`.

Phạm vi 1.000 m². W30 đã làm 600, nghiệm thu 540. W31 thêm 100 và 90 thì lũy kế 700 và 630 m², còn 300, chờ nghiệm thu 70. Nhập lại phiếu không tăng tổng. Đổi UID thiếu bảng nối thì giữ dòng liên quan.

Giao bảng cầu nối hai kỳ, biểu đồ nhân lực và phương án có căn cứ cho kỹ sư QLDA và PM. Ghi cả công việc trễ hơn và đỉnh nhân lực thấp hơn nếu có đánh đổi. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
