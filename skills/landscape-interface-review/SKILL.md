---
name: landscape-interface-review
description: "Kiểm vị trí hố cây, khoảng cách tới hạ tầng và cao độ tiếp giáp theo cùng mặt bằng, hệ tọa độ và bản sửa."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Rà cảnh quan và hạ tầng kỹ thuật

> Rà 16 hố trồng cây với tuyến hạ tầng và cao độ sân.

1. Ghép mặt bằng trồng cây với bản vẽ hạ tầng, mã hố, kích thước và hệ cao độ. Chỉ áp dụng khoảng cách, độ dốc và quy tắc do hồ sơ đã cấp quy định.
2. Mẫu có 16 hố, trong đó CT05 và CT06 cần nhóm hạ tầng xác minh. Tách 14 vị trí còn lại. Khi kiểm cao độ sân, thiếu một đầu thì ghi vị trí thiếu và để trống độ dốc.
3. Chuyển họa đồ vị trí, bảng khối lượng cùng các giao diện cần xác nhận cho chủ trì cảnh quan và hạ tầng. Không tự dời cây hoặc thay đổi cao độ thiết kế.

## Lệnh Hub

- `landscape_interface_review` · Ghép mặt bằng cảnh quan và hạ tầng đúng hệ, lần phát hành và phạm vi. Khoanh từng hố cần kiểm, giữ riêng khối lượng đã đối chiếu.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R26 · Đối chiếu vùng bảo vệ cây và tuyến ngầm

Với `landscape_interface_review`, dùng `source_id` trỏ bản kê `review-r26-v1` của `vn-landscape-architect`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận mã cây, tâm hoặc ranh bảo vệ, đường gấp khúc tuyến, lần đo, hệ tọa độ, đơn vị và cách đo khoảng cách trong hồ sơ. Tách tuyến dự kiến, chưa đo và đã xác nhận. Kiểm cả hình chiếu lên đoạn lẫn đầu mút.

Bộ nguồn mẫu gồm `epochs`, `rules`, `routes`, `vertices`, `trees`.

Với quy tắc mẫu đo ngang từ tâm 1,00 m, T07 cách tuyến 0,85 m thì thiếu 0,15 m. T08 cách 1,20 m đủ số đo. Tuyến chưa xác minh hoặc khác hệ tọa độ không được dùng để kết luận.

Giao bảng cây và đoạn tuyến gần nhất, điểm cần khảo sát lại cho chủ trì cảnh quan và hạ tầng. Không tự dời cây hoặc tuyến. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
