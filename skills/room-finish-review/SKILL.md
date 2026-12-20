---
name: room-finish-review
description: "So nhiệm vụ thiết kế, diện tích, mã phòng, bảng vật liệu và hồ sơ duyệt. Sàng lọc phương án mặt bằng khi có điều kiện bắt buộc."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Đối chiếu mặt bằng, mã phòng và hoàn thiện

> Phòng P301 được tách thành hai phòng. Kiểm diện tích và mã cũ còn sót.

1. Chốt tầng, khu, quy tắc đo, phiên bản kiến trúc và phạm vi bàn giao. Ghép mã phòng qua bảng đổi tên, tách và gộp. Ranh hở phải chuyển kiểm trước khi kết luận diện tích.
2. P301 rộng 30 m² tách thành 12 và 18 m². Tổng không đổi, nhưng biểu còn mã P301 vẫn cần sửa. Đối chiếu riêng từng bảng. Chuyển chủ trì kiến trúc danh mục tờ bị ảnh hưởng.
3. Với nội thất, đối chiếu đúng bề mặt P301A. VL07 trên bản vẽ và VL09 trên phiếu phải xin xác nhận. Giữ khối lượng đủ căn cứ theo đơn vị riêng. Chuyển điểm chờ, khoảng tiếp cận và giao diện kỹ thuật cho cơ điện.
4. Dùng `design_rank_layouts` khi có phương án hình chữ nhật và yêu cầu rõ. Loại vi phạm bắt buộc trước khi áp trọng số. Nêu lý do, trường hợp đồng điểm và phần chưa đủ dữ liệu. Kiến trúc sư quyết định phương án.

## Lệnh Hub

- `design_room_reconcile` · Xác minh phạm vi, cách đo, ranh khép kín và quan hệ mã phòng qua các lần sửa. Kiểm cả mặt bằng, bảng phòng và chỉ tiêu liên quan.
- `design_finish_reconcile` · Kiểm bảng phòng, mã bề mặt, bản vẽ, phiếu duyệt và điểm chờ cơ điện. Chỉ tổng hợp các dòng rõ vật liệu và cùng đơn vị.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R25 · Kiểm kích thước đồ đóng theo ô chờ thực đo

Với `design_finish_reconcile`, dùng `source_id` trỏ bản kê `review-r25-v1` của `vn-interior-designer`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận bản triển khai tủ, kích thước lọt lòng đã đo ở nhiều cao độ, lớp hoàn thiện, khe theo phiếu, đầu chờ điện và lần sửa. Giữ vị trí từng số đo và thống nhất mm. Không trừ lớp hoàn thiện hai lần.

Bộ nguồn mẫu gồm `room_aliases`, `epochs`, `cabinets`, `clearances`, `measurements`, `electrical`.

Ô hẹp nhất 1.192 mm. Tủ 1.200 mm và hai khe 3 mm theo phiếu cần 1.206 mm, thiếu 14 mm. Thiếu số đo trên thì giữ riêng ô đó. Tủ khác đủ số đo vẫn đối chiếu được.

Giao bảng theo mã đồ, điểm đo khống chế và đầu chờ xung đột cho chủ trì nội thất và cơ điện trước khi chuyển xưởng xem xét. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
