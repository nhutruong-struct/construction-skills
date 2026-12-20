---
name: fm-workorder-review
description: "Đối chiếu sổ tài sản với bảo hành, lịch theo ngày hoặc giờ chạy, phiếu công việc và bằng chứng trước khi lập báo cáo vận hành."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Rà lịch bảo trì và phiếu chuyển ca

> Tổng hợp phiếu bảo trì đến hạn trong tháng, tỷ lệ đúng hạn và việc còn mở.

1. Chốt kỳ báo cáo, tài sản, vị trí và số sê-ri. So ngày lắp, bảo hành, quy tắc đến hạn, ngày đọc đồng hồ và phiếu cùng tài sản. Tách phiếu chưa xác minh hoặc sai tài sản.
2. Trong 12 phiếu đến hạn, 9 phiếu hoàn tất đúng hạn, 1 trễ và 2 còn mở quá hạn. Tỷ lệ đúng hạn là 9/12 = 75%. Khi thiếu bằng chứng làm thay đổi phân loại, giữ trống tỷ lệ và chỉ ra việc cần bổ sung.
3. Ghép mã tài sản bàn giao BIM với sổ vận hành khi cùng dự án và cùng lần sửa. Giao trưởng kỹ thuật danh sách quá hạn, tình trạng chứng từ, người nhận và công việc chuyển ca. Không tự đóng phiếu hay điều khiển thiết bị.

## Lệnh Hub

- `fm_workorder_review` · Khớp mã tài sản, số sê-ri, vị trí, ngày lắp, hạn bảo hành, lịch và bằng chứng từng phiếu. Tách việc hoàn tất trễ, đang mở và cần xác minh.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Kiểm lại trước khi bàn giao

Tách phiếu còn mở từ kỳ trước khỏi tỷ lệ đúng hạn tháng này. Đối chiếu các phiếu chuyển ca theo ngày và theo giờ máy riêng.

## R33 · Chuyển tiếp phiếu quá hạn ngoài kỳ báo cáo

Với `fm_workorder_review`, dùng `source_id` trỏ bản kê `review-r33-v1` của `vn-facility-manager`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận phiếu mở đầu kỳ, thay đổi trạng thái, tài sản, số sê-ri, hạn ngày hoặc giờ máy, phiếu đóng và người nhận ca. Nối bằng mã phiếu, nhóm theo căn cứ đến hạn và giữ thử lịch sử mở lại.

Bộ nguồn mẫu gồm `period`, `assets`, `register`, `moves`, `orders`, `opening`, `events`, `evidence`, `readings`.

Tháng 7 có 11 phiếu đến hạn, 9 đúng hạn = 81,82%. WO-11 trễ trong tháng và WO-12 tồn tháng 6 phải cùng chuyển ca. Khi WO-12 có căn cứ hoàn tất thì còn một phiếu chuyển, mẫu số tháng 7 vẫn 11.

Giao hai bảng riêng cho trưởng ca và trưởng kỹ thuật, một bảng tỷ lệ trong kỳ và một sổ tồn cần theo tiếp. Không tự đóng phiếu hoặc chỉ đạo vận hành. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
