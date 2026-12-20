---
name: geotech-water-observations
description: "Dùng để kiểm chuỗi quan trắc nước dưới đất ở từng hố theo mốc, cao độ đầu ống, độ sâu, giờ đo và thông số nhóm thiết kế móng đang dùng."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Đối chiếu chuỗi quan trắc nước theo hố

> Ghép mực nước đo theo ngày với cao độ đầu ống tại từng hố và so bảng bên móng.

Nhận mã hố và ống, cao độ điểm đọc, độ sâu đo xuống, thời điểm, đơn vị, hệ cao độ và bản thông số mà nhóm móng đang dùng. Tách khi thay đầu ống hoặc chưa có liên hệ giữa hai mốc.

Gọi `geo_water_level_review` với `source_id` trỏ bản kê `review-r23-v1` trong kho dự án được phép đọc. Mỗi bảng có mã nguồn riêng, lần sửa và SHA-256. Xem [bộ dữ liệu giả định](examples/packet.json) và [đầu vào, biên nhận](examples/case.json).

## Khi nhận hồ sơ và trả kết quả

Bộ nguồn mẫu gồm `epochs`, `benchmarks`, `heads`, `observations`, `foundation`.

Cao độ đầu ống +100,200 m trừ độ sâu 1,400 m được +98,800 m. So bản nhận +98,400 m, chênh +0,400 m. Dòng thiếu mốc phải chờ. Hai lần đọc cùng ngày khác giờ phải giữ riêng.

Giao đồ thị theo hố, bảng chênh và danh sách bản tính đang dùng số cũ cho chủ trì địa kỹ thuật và nhóm móng. Không tự chọn mực nước thiết kế. Đọc `evidence_rows` và các dòng đang chờ. Không ghi đè bản đã phát hành.
