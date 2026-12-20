---
name: mep-connection-review
description: "Khi đổi hãng hoặc thay đổi thông số, đối chiếu bảng máy, tài liệu hãng, sơ đồ, đầu nối và lỗ chờ theo từng hệ."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Kiểm tra đầu nối thiết bị cơ điện

> AHU-03 đổi hãng, cần kiểm lại nguồn điện, thoát nước ngưng và lỗ chờ.

1. Chốt thiết bị, bộ môn, vị trí, mã nhà cung cấp, phiên bản bảng máy và tờ cần kiểm. Lấy thông số điện, lưu lượng, kích thước và vị trí đầu nối theo đúng mã cổng, cấp và hồi.
2. Ghép cổng AHU-03 theo đơn vị tương thích. Khi đổi hãng, mẫu chỉ có cấp điện và nước ngưng cần xác nhận lại. Tờ cũ hoặc hai đầu nối chung mã làm mất căn cứ ghép.
3. Chuyển yêu cầu lỗ chờ cho kết cấu và đường tiếp cận cho kiến trúc. Để riêng phần cần kiểm hình học. Chỉ khi đủ hai mô hình mới dùng `bim_detect_clashes`. Giao nhóm vận hành mã đã kiểm cùng người phụ trách.

## Lệnh Hub

- `mep_connection_reconcile` · Ghép mã thiết bị và lần sửa với tài liệu hãng, bảng máy, sơ đồ và vị trí. So từng đầu nối và chuyển các sai khác theo bộ môn.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
