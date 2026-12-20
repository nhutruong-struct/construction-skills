---
name: site-diary-review
description: "Đối chiếu sản lượng tổ đội với phiếu giao việc và biên bản theo WBS, vị trí, đơn vị để lập nhật ký thi công và dự kiến ca sau."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Kiểm tra nhật ký và công việc chuyển ca

> Đội báo 65 m², biên bản có 50 m², ca sau còn bao nhiêu?

1. Chốt ngày, ca, WBS, hạng mục, khu vực, đơn vị và mốc kế hoạch. Xin phiếu tổ và biên bản cùng phạm vi. Ghi riêng mặt bằng chưa bàn giao, như trục B4.
2. Kiểm hai tổ có báo trùng không. So 80 m² kế hoạch với 65 m² tổ báo và 50 m² đã có biên bản. Còn 15 m² chưa làm và 15 m² chờ đối chiếu. Biên bản chỉ xác nhận 45 m² thì giữ 45 m² riêng.
3. Nếu thiếu kế hoạch, chỉ báo phần còn chờ, để trống phần chưa làm. Không chia đều khối lượng còn thiếu cho các vị trí. Đổi đơn vị hoặc phạm vi phải có căn cứ mới ghép.
4. Giao QA/QC các dòng cần biên bản. Giao chỉ huy trưởng công việc chuyển ca, căn cứ từng mũi và vướng mắc chờ bàn giao. Khi nhận bổ sung, lập lần đối chiếu mới.

## Lệnh Hub

- `site_output_reconcile` · Ghép nhật ký, phiếu giao việc và biên bản theo WBS, ca, vị trí, đơn vị. Tách việc chưa làm, làm lại và phần còn chờ biên bản.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R02 · Nhật ký theo bản vẽ có hiệu lực tại giờ thi công

Với `site_output_reconcile`, dùng `source_id` trỏ bản kê `review-r02-v1` của `vn-site-engineer`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối dòng nhật ký với WBS, tầng, trục, ô chờ, số tờ, lần sửa và giờ nhận theo sổ phát hành. So thời điểm làm với căn cứ thay thế. Không lấy tên tệp mới nhất làm bản có hiệu lực.

Bộ nguồn mẫu gồm `shifts`, `issues`, `diary`, `inspections`.

B4 ghi 500 mm ở R02 và 520 mm ở R03. Chênh +20 mm. Chưa xác nhận giờ áp dụng thì đánh dấu hai việc phụ thuộc B4, giữ nguyên việc độc lập ở B5. Có xác nhận sau ca thì giữ lịch sử R02 của ca đó.

Giao trích nhật ký, danh sách công việc và yêu cầu làm rõ cho quản lý hồ sơ, chủ trì thiết kế và chỉ huy trưởng. Trả đúng dòng cho tổ ghi nhật ký. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
