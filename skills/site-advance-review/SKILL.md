---
name: site-advance-review
description: "So phiếu tạm ứng, chứng từ quyết toán, hoàn trả và số còn phải giải trình theo công trình, người nhận và thời điểm chốt."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Đối chiếu tạm ứng tại công trường

> Tạm ứng TU-08 còn bao nhiêu sau quyết toán và hoàn tiền?

1. Đối chiếu mã tạm ứng, công trình, người nhận, ngày và chứng từ gốc. Tách dòng không cùng phạm vi. Một chứng từ lặp không thể tăng số đã quyết toán.
2. TU-08 còn 30 − 21 − 4 = 5 triệu đồng sau quyết toán và hoàn tiền. Trong đó 3 triệu chờ chứng từ, 2 triệu chưa giải trình. Không tự hạch toán hai khoản này.
3. Giao người nhận tạm ứng danh sách cần bổ sung theo chứng từ. Chuyển kế toán kiểm phần còn lại cùng kỳ và căn cứ. Khi hoàn ứng, so lại phiếu thu, lưu vết điều chỉnh và giữ bản nháp kỳ trước.

## Lệnh Hub

- `site_advance_review` · Khớp phiếu chi, người nhận, dự án, kỳ, chứng từ quyết toán và hoàn trả. Phân loại khoản chờ chứng từ và số chưa giải trình.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
