---
name: equipment-shift-log
description: "Chốt thời gian làm việc, chờ, bảo trì, số chuyến và chênh đồng hồ máy từ phiếu ca và nhật trình."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Đối chiếu nhật trình ca máy

> Ca máy tám giờ có 18 chuyến. Đối chiếu giờ làm, giờ chờ và bảo trì.

1. Khớp mã tài sản, ca, người giao nhận, múi giờ và hai số đồng hồ. Đối chiếu từng đoạn thời gian với nhật trình, không cộng khoảng chồng lấn.
2. Trong 8 giờ của mẫu, máy làm 5 giờ, chờ 2 giờ và bảo trì 1 giờ. Xác định đồng hồ ghi khi làm việc hay cả khi chờ rồi mới so số tăng. Chưa rõ quy ước thì chuyển bộ phận cơ giới kiểm.
3. Đếm 18 chuyến theo phiếu duy nhất cùng xe và nơi nhận. Chưa có phiếu đo thì để trống m³. Không lấy số chuyến nhân dung tích danh định.
4. Giao cơ giới chênh giờ, chứng từ thiếu, khu vực và mã ca. Báo chỉ huy trưởng ảnh hưởng đến mũi thi công. Không tự phân công hay chỉ đạo vận hành.

## Lệnh Hub

- `equipment_shift_review` · Kiểm mã máy, đồng hồ đầu và cuối, từng khoảng giờ và phiếu chuyến. Không suy ra thể tích khi thiếu phiếu xác nhận.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Kiểm lại trước khi bàn giao

Đối chiếu số chuyến với dòng phát hành. Phiếu chưa khớp không làm mất giờ làm, giờ chờ và bảo trì đã có căn cứ riêng.

## R05 · Ghép phiếu nhiên liệu đúng máy và ca qua đêm

Với `equipment_shift_review`, dùng `source_id` trỏ bản kê `review-r05-v1` với mã tổ `vn-equipment-operator`. Đội trưởng nhập thay theo [phụ lục tổ vận hành máy](../vn-foreman/references/crews/vn-equipment-operator.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Ghép mã máy, đầu và cuối ca, múi giờ, số phiếu, dòng cấp, số lít, chứng từ trả và nơi nhận. Chốt cách tính phiếu đúng thời điểm giao ca. Không suy mức tiêu hao từ lượng cấp.

Bộ nguồn mẫu gồm `shifts`, `machine_logs`, `fuel_tickets`.

Ca MX06 từ 20:00 đến 04:00 có phiếu 40 L đúng máy và 20 L ghi MX08. Chỉ ghi nhận 40 L cho MX06. Phiếu 40 L nhập lặp vẫn là 40 L. Phiếu lúc 04:00 chỉ được xếp một ca theo quy ước đã khai.

Giao bảng cấp trả đối chiếu nhật trình và danh sách phiếu sai máy cho điều phối cơ giới và kế toán vật tư. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
