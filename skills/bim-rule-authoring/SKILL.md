---
name: bim-rule-authoring
description: "Dùng khi cần đối chiếu quy tắc IFC/IDS và ảnh hưởng thay đổi thư viện theo nhóm đối tượng qua hai lần kiểm."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Kiểm bộ quy tắc và thư viện BIM

> Kiểm bộ quy tắc BIM và so lỗi thuộc tính giữa hai lần xuất IFC.

Trước hết lấy phạm vi độc lập làm mẫu số. Ghép mã quy tắc, phiên bản thư viện và GlobalId. So cả kiểu, đơn vị, cấp gán Type hoặc Instance khi có định nghĩa gốc. Nếu hai tham số cùng tên mà chưa biết GUID, yêu cầu bảng định nghĩa trước khi kết luận trùng.

1. Đếm đối tượng đủ điều kiện, thực kiểm và bị loại. So báo cáo IDS với phạm vi, giữ riêng giá trị rỗng và thuộc tính thiếu.
2. Đối chiếu lần trước theo cùng khóa. Phần tử biến mất không chứng minh đã sửa. Khi đổi phạm vi, báo số không thể so sánh.
3. Gửi người dựng hình danh sách mã cần sửa và người phụ trách thư viện các lỗi dùng chung. Trình BIM Manager kiểm bộ quy tắc trên tập đúng, sai và ngoài phạm vi.

## Lệnh Hub

- `bim_rule_pack_review` · Đối chiếu phiên bản thư viện, phạm vi, mã đối tượng, bộ quy tắc và hai lần kiểm. Tách thiếu, rỗng và ngoài phạm vi.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R34 · Xác định đúng đối tượng phải áp dụng quy tắc

Với `bim_rule_pack_review`, dùng `source_id` trỏ bản kê `review-r34-v1` của `vn-bim-specialist`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận bộ quy tắc, danh mục đối tượng độc lập, phiên bản phân loại, mã đối tượng, thuộc tính, kiểu dữ liệu, cấp kiểu hay cá thể và ngoại lệ có căn cứ. Tách nhóm áp dụng, ngoài phạm vi và chưa xác định trước khi đánh giá.

Bộ nguồn mẫu gồm `rules`, `objects`, `classifications`, `properties`, `exceptions`.

12 tường có 7 thuộc phạm vi, 4 ngoài phạm vi, 1 chưa phân loại. Trong 7 có 5 đạt, 2 lỗi. Tỷ lệ đạt tính trên 7, phải hiện cả 1 đối tượng chưa xác định. Đổi phiên bản quy tắc phải giải thích thay đổi mẫu số.

Giao bảng phạm vi, danh sách lỗi theo mã đối tượng và bộ ca kiểm lại cho quản lý thư viện, nhóm dựng hình và BIM Manager. Không sửa Family hoặc tiêu chuẩn dự án. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
