---
name: bim-delivery-readiness
description: "Đối chiếu kế hoạch tổng, kế hoạch nhóm, BEP, ma trận trách nhiệm, tệp nhận và bằng chứng kiểm đúng lần phát hành."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Rà điều kiện giao nộp BIM

> Kế hoạch tổng có ba gói. Rà gói thiếu trong kế hoạch nhóm và người chịu trách nhiệm.

1. Với ba nguồn cũ `manifest_id`, `bep_id`, `matrix_id`, lệnh rà các tệp đã có và trả số vi phạm, số thiếu trách nhiệm và mã báo cáo. Muốn kiểm cả phần chưa nộp, thêm đồng thời `expected_id` và `review_evidence_id`.
2. Với năm nguồn, lấy kế hoạch tổng làm gốc. Ba gói dự kiến nhưng nhóm chỉ kê hai thì giữ P03 cơ điện trên bảng, ghi người duyệt còn thiếu. Đối chiếu riêng tệp nộp sai định dạng và biên bản khác phiên bản.
3. Giao danh sách theo mốc cho trưởng bộ môn, người kiểm và PM. Khi nhận biên nhận, dùng `cde_reconcile_delivery` trên bản chụp riêng. Kết quả nội bộ không thay quyền công bố, ký duyệt hoặc thao tác CDE.

## Lệnh Hub

- `cde_check_delivery` · Ghép kế hoạch tổng, kế hoạch nhóm, BEP và ma trận trách nhiệm với bản nhận cùng bằng chứng kiểm. Giữ cả gói còn thiếu trên danh sách.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## So bản chụp trước khi đề xuất

Dùng `cde_propose_sync` với gói đã đối chiếu, nguồn quyền và phiên bản bản chụp được phép dùng. Nếu đổi phiên bản hoặc thiếu căn cứ, đọc danh sách xung đột và yêu cầu người quản lý xác minh. Bản xem nội bộ không có quyền ghi, không đồng bộ BCF và không phải một kế hoạch có thể phê duyệt.

## Kiểm lại trước khi bàn giao

Khớp danh mục chưa đủ để xác nhận cùng nội dung. Đối chiếu dấu kiểm và đọc bản sao đã đăng ký đúng quyền. Chỉ giữ lại các gói có sai lệch hoặc thiếu bằng chứng.

## R31 · Xác nhận đúng tệp nhận, tệp đã kiểm và tệp chuyển tiếp

Với `cde_check_delivery`, dùng `source_id` trỏ bản kê `review-r31-v1` của `vn-bim-manager`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận ID tệp, mã phiên bản của nơi lưu, gói, mốc, tệp được phép đọc, biên nhận và biên bản kiểm. Đối chiếu SHA-256 tính từ tệp với cả hai bản ghi. Nối các gói chuyển tiếp theo đúng phiên bản. Không dùng ETag thay cho SHA-256.

Bộ nguồn mẫu gồm `packages`, `team_plans`, `files`, `receipts`, `reviews`, `dependencies`, `sheet_links`.

P01 cùng tên và R2 nhưng dấu tệp nhận khác tệp đã kiểm thì giữ P01, P02 độc lập vẫn đạt. P03 thiếu kế hoạch nhóm vẫn chờ. Khi thay biên bản P01, chỉ mở lại các gói phụ thuộc. Thiếu tệp thì ghi rõ chỉ so được danh mục.

Giao bảng đối chiếu tệp, người kiểm, căn cứ cần thay và phạm vi phải kiểm lại cho quản lý BIM, kiểm soát tài liệu và PM. Không đồng bộ CDE. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
