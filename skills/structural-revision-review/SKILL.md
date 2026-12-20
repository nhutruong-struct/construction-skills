---
name: structural-revision-review
description: "Dùng khi kỹ sư kết cấu đối chiếu bảng phản lực với tải nhóm móng nhận, cần truy dấu, đơn vị và tổ hợp."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Đối chiếu phản lực và tải chuyển xuống móng

> Đối chiếu phản lực cột từ ETABS với bảng tải chuyển cho nhóm móng.

Đặt bảng phân tích và bảng nhận cạnh nhau. Ghép theo cấu kiện, tầng, điểm đặt, hệ trục, tổ hợp, bước phân tích và thành phần. Nếu một cột có nhiều nút, chỉ tổng hợp theo quy tắc ghép do kỹ sư xác nhận.

Đổi lực về cùng đơn vị theo bảng nguồn, giữ riêng mô men. Kiểm cả quy ước tải truyền và phản lực. Tính chênh bằng giá trị nhận trừ nguồn sau quy đổi. Thiếu quy ước dấu, thông tin bao tải hoặc dung sai thì để trống phần chưa kết luận được. Giao hai dòng gốc và phép đổi cho cả người giao lẫn người nhận kiểm lại trước khi dùng.

## Lệnh Hub

- `structural_revision_reconcile` · Kiểm cùng tổ hợp, hướng trục, quy ước dấu và đơn vị. Trả chênh nhận trừ nguồn với hai dòng chứng cứ.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Trước khi chọn phương án

Dùng `design_structural_options` để so lưới trục, nhịp, vật liệu, tải và giả thiết đã khai báo. Đọc cả `options_id` và `assumptions_id`. Chuyển chủ trì chọn phương án cần phân tích. Kết quả chưa chứng minh khả năng chịu lực, chuyển vị hoặc sự phù hợp tiêu chuẩn.
