---
name: qs-period-review
description: "Ghép quy tắc đo bóc, phạm vi bản vẽ, biên bản nghiệm thu và lũy kế hai kỳ theo mã BOQ để lập bảng khối lượng."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Đối chiếu khối lượng kỳ này

> Đối chiếu khối lượng nghiệm thu kỳ này với lũy kế kỳ trước và thể tích thiết kế sàn.

1. Kiểm mã BOQ, hạng mục, vị trí, quy tắc đo và lần sửa. Đối với sàn mẫu, trừ 20 m² theo quy tắc đã cấp, đổi 150 mm thành 0,15 m. Thiết kế là (420 − 20) × 0,15 = 60 m³.
2. So ngày chốt và mã biên bản trên cùng phạm vi. Lũy kế 56 m³ trừ kỳ trước 40 m³ còn 16 m³ kỳ này. Giữ 4 m³ chênh với thiết kế để hỏi lại. Không tính thành số được thanh toán.
3. Trùng phiếu, đổi đơn vị hoặc điều chỉnh giảm thiếu giải trình phải tách riêng. Giao QS kiểm chéo số đo và chuyển hợp đồng khối lượng có căn cứ. Giữ lần cũ để kiểm lại khi có bản sửa.

## Lệnh Hub

- `qs_period_review` · Kiểm bản vẽ và quy tắc đo, phạm vi từng biên bản, mốc chốt và kỳ trước. Tách khối lượng thiết kế, đã nghiệm thu và đề nghị thanh toán.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R14 · Giữ khối lượng khi cấu kiện tách hoặc gộp

Với `qs_period_review`, dùng `source_id` trỏ bản kê `review-r14-v1` của `vn-quantity-surveyor`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận BOQ, vị trí, hai lần trích, GUID cũ và mới, bảng chuyển mã do thiết kế xác nhận, đơn vị và lũy kế kỳ trước. Dùng `qto_diff` để tìm phần thay đổi rồi đối chiếu bảo toàn khối lượng từng nhóm.

Bộ nguồn mẫu gồm `before`, `after`, `groups`, `mappings`, `certificates`.

12 m³ tách thành 5 và 7 m³ thì tăng 0. Thêm 2 m³ độc lập thì tăng 2 m³. Thiếu ánh xạ cho hai phần tách thì giữ nhóm 12 m³ chờ, không cộng lại với kỳ trước và không chặn 2 m³ độc lập.

Giao bảng chuyển mã và bảng giải trình chênh lệch cho chủ trì thiết kế, trưởng QS và hợp đồng. Tách khối lượng thiết kế, nghiệm thu và đề nghị thanh toán. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
