---
name: standards-trace
description: "Dùng khi cần tìm phiên bản tiêu chuẩn, quy chuẩn hoặc chỉ dẫn trong danh mục đã cấp và truy vị trí điều khoản được phép đọc."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Tra cứu căn cứ của dự án

> Tra danh mục tiêu chuẩn theo số hiệu, bộ môn và ngày áp dụng.

Nếu chưa có danh mục dự án, dùng [chỉ mục khởi đầu](../../docs/standards-starter.md) để lập danh sách cần xin. Chẳng hạn, tra TCVN 2737:2023 cho tải trọng và tác động. Phải xác minh hiệu lực trước khi dùng. Chỉ mục không chứa điều khoản, dung sai hoặc xác nhận áp dụng.

Chốt câu hỏi, bộ môn, địa bàn, ngày chốt, danh mục áp dụng và phiên bản hợp đồng. Tìm theo số hiệu hoặc tên, để năm trống khi cần liệt kê các bản. Kiểm thời điểm áp dụng, bản thay thế và điều khoản chuyển tiếp. Không tự chọn bản mới nhất.

Chọn đúng mã ứng viên với người phụ trách. Chỉ tra vị trí điều, bảng, trang khi dự án cho phép đọc chỉ mục và đã đối chiếu bản nguồn. Không chép nội dung hạn chế. Ghi xung đột và chuyển người phụ trách xác minh. Chỉ chuyển quy tắc số đã xác nhận và cùng đơn vị sang `design_check_rules`.

## Khi một yêu cầu có nhiều căn cứ

Với `standard_clause_trace`, đặt `project_rules_id` trỏ ma trận `standards-matrix-v1` và `licensed_asset_id` là `null`. Mỗi yêu cầu có phạm vi, người kiểm và danh sách căn cứ kèm chỉ mục vị trí đã cấp quyền. `candidate_id` chỉ dùng để kiểm đúng bộ nguồn. Không lấy thứ tự căn cứ làm thứ tự ưu tiên.

Nếu hai căn cứ xung đột, giữ cả hai và ghi yêu cầu đó ở trạng thái chờ. Kiểm riêng quyết định xác nhận, ngoại lệ, địa bàn, ngày và phiên bản. Chuyển các yêu cầu độc lập có đủ chỉ mục cho người phụ trách. Đọc `data.changes` khi có ma trận trước. Mẫu [ma trận ba yêu cầu](examples/matrix.json) có một dòng xung đột.

## Lệnh Hub

- `standard_lookup` · Cần danh mục được phép đọc, địa bàn, bộ môn và ngày tra. Liệt kê các phiên bản, kiểm điều khoản chuyển tiếp và quyền đọc.
- `standard_clause_trace` · Đối chiếu bản được dự án chọn, phạm vi, đơn vị và chỉ mục đã cấp quyền. Chỉ trả vị trí, người kiểm và nội dung cần xác nhận.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.
