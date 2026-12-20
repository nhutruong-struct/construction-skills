---
name: project-controls
description: "Dùng khi chốt tuần từ bản xuất MS Project hoặc Excel, đối chiếu BOQ, năng suất và phương án bù tiến độ theo ca."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  locale: vi-VN
---

# Kiểm soát tiến độ, khối lượng và nhân lực

> Lập báo cáo tuần về tiến độ, khối lượng và nhân lực trên Excel.

Hỏi ngày chốt, kỳ, phiên bản đường cơ sở và khu vực cần báo cáo. Nhận bảng công việc, kế hoạch ngày, BOQ, nhật ký, biên bản nghiệm thu, nguồn lực và phân công cùng kỳ. Với MS Project, lấy TaskUID trong cùng tệp, xác nhận lịch và bảng ghép khi đổi bản. Không dùng số thứ tự dòng làm mã.

1. Kiểm liên kết công việc và chia dòng theo vị trí, đơn vị. Loại trùng theo phiếu và lần sửa. Không trộn phần làm lại với sản lượng mới hoặc dùng phần trăm thời lượng làm phần trăm khối lượng.
2. So lũy kế kế hoạch, đã làm và nghiệm thu. Chỉ dùng giờ công của đúng tổ, kỳ và phạm vi để suy năng suất. Tách ca thiếu người, trùng lịch và mặt bằng chưa bàn giao.
3. So các phương án theo lịch làm việc và nguồn lực. Tác động trên một mũi chưa đủ để kết luận chậm toàn dự án. Không ghi ngược vào MPP. Chuyển PM xem xét dự báo, điều kiện chưa thỏa và bảng đề nghị thay đổi.

Lần lượt truyền `schedule_id`, `progress_id`, `labor_id` và `forecast_id` do từng bước trả về. Nếu một nguồn thay đổi thì chạy lại các bước phụ thuộc, giữ lần trước để so.

## Lệnh Hub

- `project_schedule_import` · Chốt mã dự án, phiên bản kế hoạch gốc, lịch, ngày dữ liệu và TaskUID. Dùng Excel, CSV hoặc XML đã xuất, không sửa MPP.
- `progress_quantity_track` · Ghép BOQ, vị trí và TaskUID. Kiểm cùng đơn vị và kỳ. Tách khối lượng làm lại và số chờ nghiệm thu.
- `labor_capacity_review` · Đối chiếu lịch tổ, tay nghề, giờ có mặt, phân công trùng và sản lượng mới trước khi tính năng suất.
- `schedule_update_review` · Từ khối lượng còn lại và năng suất có căn cứ, kiểm lịch từng ca, mặt bằng, nhân lực, ràng buộc và mốc bàn giao.
- `project_controls_report` · Dùng cùng ngày chốt cho lịch, sản lượng, giờ công và các phương án. Giao bảng vướng mắc cùng dự thảo thay đổi cho PM.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Kiểm rủi ro và cân đối nguồn lực

Với `schedule_risk`, kiểm từng phân bố thời lượng, tương quan, lịch, ngày chốt và mốc. Đọc P50, P80 và số lượt trễ trên tổng lượt. Mẫu 486/1.000 chỉ mô tả dữ liệu giả định. Chưa có phân bố thì xin bổ sung.

Với `schedule_optimize`, kiểm tải từng ca, diện tích sẵn sàng, tổ, chi phí và mốc. So từng mục tiêu `finish`, `cost`, `peak`. Phân biệt hết giới hạn tìm kiếm với không có phương án khả thi. Ghép kết quả về báo cáo trên cùng kỳ, đưa chênh lệch cho PM và giữ lịch gốc.

## Kiểm lại trước khi bàn giao

Khai rõ bảng chỉ có phát sinh trong kỳ hay toàn bộ lịch sử. Nếu thiếu số đầu kỳ, để trống lũy kế và khối lượng còn lại, ghi riêng sản lượng trong kỳ.
