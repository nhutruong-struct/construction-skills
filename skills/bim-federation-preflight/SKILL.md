---
name: bim-federation-preflight
description: "Kiểm đủ bộ môn, phiên bản, hệ tọa độ, cặp kiểm và phạm vi lượt chạy trước khi đánh giá các vấn đề phối hợp."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Kiểm nguồn trước khi phối hợp BIM

> Báo cáo không có va chạm nhưng thiếu mô hình ống. Rà các vấn đề chưa kiểm lại.

1. Dựng danh mục dự kiến và thực nhận theo mô hình, khu vực, mốc, lần xuất và hệ tọa độ. Ghép ma trận cặp với phạm vi phép kiểm và các mã vấn đề đã có.
2. Nếu thiếu mô hình ống thì kết quả không có va chạm vẫn chưa đủ căn cứ. Mẫu phải giữ 8 vấn đề chờ kiểm lại. Không dùng kết quả lần cũ để xác nhận bản sửa mới.
3. Liệt kê cặp cần chạy lại, phiên bản thiếu và người phụ trách. Khi có báo cáo cùng phạm vi, so với `navis_reconcile_saved` và `clash_bcf_review`. Không tự đóng BCF hoặc ghi dữ liệu lên môi trường chung.

## Lệnh Hub

- `bim_federation_preflight` · Chốt danh mục mô hình, lần sửa, tọa độ và từng cặp bộ môn. Kiểm phạm vi trước khi dùng kết quả va chạm để cập nhật vấn đề.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
