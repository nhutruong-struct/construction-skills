---
name: geotech-sample-trace
description: "Đối chiếu hồ sơ khoan, khoảng sâu, giao nhận mẫu và kết quả thí nghiệm trước khi lập bảng chỉ tiêu hoặc bàn giao địa kỹ thuật."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Truy mẫu, hố khoan và lớp đất

> Truy mẫu M07 ở hai hố khoan, xác định lớp đất và bảng bị ảnh hưởng.

1. Khoanh công trình, hố khoan, mốc cao độ và khoảng chiều sâu. Nối phiếu lấy mẫu, niêm phong, phiếu giao phòng thí nghiệm và lần phát hành kết quả.
2. M07 có ở cả HK-02 và HK-03. Giữ hai dòng riêng và chỉ ra bảng, khoảng sâu, lớp đất liên quan. Không gộp cùng mã hoặc tự chọn kết quả mới nhất của một hố khác.
3. Khi có bản sửa, so giá trị và đơn vị trước sau. Xin phòng thí nghiệm xác nhận nguồn, chuyển chủ trì địa kỹ thuật các bảng phải cập nhật. Không tự gán chỉ tiêu thiết kế.

## Lệnh Hub

- `geo_sample_trace` · Ghép hố khoan, khoảng sâu, mẫu, phiếu giao nhận và lần phát hành kết quả. Cô lập mã trùng trước khi dùng cho mặt cắt hay bảng chỉ tiêu.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
