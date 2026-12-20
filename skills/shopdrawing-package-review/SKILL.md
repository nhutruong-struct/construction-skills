---
name: shopdrawing-package-review
description: "Dùng khi rà bản nền, mặt cắt, kích thước, RFI, lần sửa và điều kiện trình từng tờ shopdrawing."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Triển khai và kiểm bộ bản vẽ thi công

> Kiểm bộ bản vẽ thi công tầng 5, kích thước từng đoạn và các RFI còn mở.

1. Chốt tầng, trục, bộ môn, ngày cần và phiên bản thiết kế được phép dùng. Kiểm đơn vị, cao độ, kích thước đối chứng và tham chiếu ngoài trên bản sao.
2. Làm một tờ điển hình trước. Đối chiếu mặt bằng với mặt cắt, từng đoạn kích thước, vị trí lỗ mở, thiết bị và vùng bảo trì. Tách số đo hiện trường khỏi kích thước thiết kế.
3. Gắn mỗi sai lệch vào tờ, chi tiết, hai nguồn và đầu mối trả lời. Khi có thay đổi, kiểm lại các tờ tham chiếu và lưu phản hồi theo lần sửa.
4. Giao danh mục, bản nháp và sổ RFI cho chủ trì bộ môn. Một tờ đủ căn cứ trình kiểm vẫn cần phê duyệt theo quy trình dự án. Không biến tọa độ dàn trang DXF thành tọa độ thi công.

## Lệnh Hub

- `shopdrawing_package_review` · Xác định bộ môn, tầng và tờ cần giao. Đối chiếu nền, mặt cắt, từng đoạn, thay đổi và RFI. Tách tờ chờ khỏi tờ có thể trình kiểm.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Trước khi xuất bộ tờ

Dùng `docs_propose_batch` trong chế độ lập và duyệt với bản trích đích xuất, tờ còn hiệu lực, kết quả kiểm, quy tắc tên và định dạng. Kiểm trùng cả tên dự kiến và tệp đã có. Đây là danh sách xem trước cục bộ, không sinh tệp phát hành hoặc ghi đè bản vẽ.
