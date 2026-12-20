---
name: contract-period-review
description: "Đối chiếu khối lượng QS với giá, xác nhận, giữ lại, thu hồi tạm ứng, thay đổi và bằng chứng chi trả của kỳ hợp đồng."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  locale: vi-VN
---

# Kiểm đề nghị thanh toán hợp đồng

> Kiểm giá trị đề nghị thanh toán sau thu hồi tạm ứng, giữ lại và phát sinh chờ duyệt.

1. Chốt mã hợp đồng, đồng tiền, kỳ trước và hiện tại. Đối chiếu bảng QS với đơn giá, các khoản việc khác, căn cứ điều chỉnh và giá trị lũy kế đã xác nhận.
2. Lũy kế tăng từ 1,9 lên 2,4 tỷ đồng, tức 500 triệu đồng. Khấu trừ 60 và 25 triệu còn 415 triệu đồng đề nghị trước thuế. Tách 80 triệu đồng phát sinh chưa duyệt.
3. Tiền thực nhận theo chứng từ là 200 triệu đồng. Không dùng số đề nghị làm số đã trả. Khi biên bản kỳ này giảm 1 m³, đối chiếu lại cả bảng QS và xác nhận kỳ trước khi chốt nháp mới.
4. Giữ sổ phát sinh có người nhận, hạn và căn cứ phản hồi. Giao QS và kế toán đối chiếu. Báo PM phần chưa thống nhất, không tự kết luận quyền hưởng.

## Lệnh Hub

- `contract_period_review` · Ghép hợp đồng, phạm vi, đơn giá, bảng QS và xác nhận hai kỳ. Kiểm khấu trừ, khoản giữ lại, phát sinh và chứng từ đã chi riêng.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
