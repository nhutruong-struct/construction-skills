---
name: tender-addendum-review
description: "So lần phát hành phụ lục với tiên lượng, đơn giá, hồ sơ chào và biểu đáp ứng. Tìm dòng chưa cập nhật trước khi trình kiểm."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Cập nhật hồ sơ dự thầu theo phụ lục

> Phụ lục đổi chiều dài ống DN100. Kiểm giá dự thầu và các biểu còn theo bản cũ.

1. Kiểm thông báo, ngày nhận, mã phụ lục và danh mục biểu chịu ảnh hưởng. Chốt thứ tự ưu tiên của tài liệu, tiêu chí bắt buộc, hạn và mẫu chào. Gặp hai lần sửa mâu thuẫn thì ghi câu hỏi cần làm rõ.
2. Ghép DN100 trên cùng quy cách và đơn vị. Từ 240 lên 265 m với 380.000 đồng/m, chênh 25 × 380.000 = 9.500.000 đồng. Giá mới của dòng là 100.700.000 đồng, chỉ trên cơ sở thuế đã khai báo.
3. Đối chiếu từng biểu với số mới. Giữ riêng biểu còn 240 m. Giao trưởng nhóm ma trận đáp ứng, vết sửa và phần chờ báo giá. Chuyển `data.requirement` cùng ngày cần đã xác nhận cho mua hàng, không nộp thầu.

## Lệnh Hub

- `tender_addendum_review` · Chốt lần phát hành, mã dòng mời thầu, quy cách, đơn vị và đơn giá. So thay đổi với từng biểu và danh mục yêu cầu.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R12 · Theo chuỗi phụ lục thay thế nhau

Với `tender_addendum_review`, dùng `source_id` trỏ bản kê `review-r12-v1` của `vn-tender-engineer`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhập BOQ gốc, số phụ lục, lần sửa bị thay thế, mã dòng, quy cách, đơn vị, đơn giá và biểu dự thầu. Dựng chuỗi thay thế theo căn cứ phát hành, không theo thứ tự tên tệp.

Bộ nguồn mẫu gồm `boq`, `addenda`, `decisions`, `offers`.

240 → 265 → 270 m, giá mẫu 380.000 đồng/m. Tăng từ gốc 11,4 triệu đồng, riêng lần cuối 1,9 triệu đồng. Hai phụ lục cùng thay một bản mà chưa rõ ưu tiên thì chưa chọn số cuối.

Giao bảng so từng phụ lục, dòng ảnh hưởng, căn cứ giá và yêu cầu làm rõ cho trưởng phòng đấu thầu. Giữ chào giá của nhà cung cấp ở đúng lần sửa. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
