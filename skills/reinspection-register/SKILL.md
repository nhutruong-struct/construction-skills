---
name: reinspection-register
description: "Rà ITP, NCR, hồ sơ vật tư, xác nhận kiểm tra lại QA/QC hoặc theo dõi kiến nghị HSE qua nhiều lần kiểm."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Theo dõi kiểm tra lại và khắc phục

> Rà ba ghi nhận HSE, việc nào có xác nhận đóng và việc nào quá hạn?

1. Chọn đúng loại hồ sơ QA/QC hoặc HSE. Khi có sự cố đang diễn ra, dừng tổng hợp và báo đầu mối khẩn cấp của dự án. Không dùng sổ để cấp phép thi công.
2. Với QA/QC, ghép mã vị trí và vòng kiểm với phiên bản bản vẽ, điểm dừng ITP, phiếu vật tư và biên bản. T01 truy BB-11. T02 thiếu phiếu và T03 còn NCR-08 mở phải giữ chờ.
3. Với HSE, so thời gian, ảnh, người nhận, hạn, người xác minh và phiếu đóng. Ảnh sau khắc phục chưa thay thế biên bản kiểm tra lại. Chuyển việc chưa có người nhận về phụ trách HSE.
4. Giữ các lần kiểm riêng theo mã và ngày. Giao người chịu trách nhiệm danh sách còn mở, hồ sơ cần bổ sung, hạn và vị trí. Đọc phản hồi mới rồi đối chiếu đúng vòng.

## Lệnh Hub

- `site_evidence_review` · Kiểm khu vực, ca, người nhận, ảnh trước và sau, kết quả kiểm lại và xác nhận đóng. Sự cố đang diễn ra phải chuyển ngay đầu mối khẩn cấp dự án.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Kiểm lại trước khi bàn giao

So lô vật liệu, vòng kiểm và yêu cầu đo. Loại phiếu sai lô, ghi lý do và giữ chờ nếu phép đo bắt buộc chưa có.
