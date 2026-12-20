---
name: weld-traceability
description: "Lập lịch sử hàn mới, sửa chữa và kiểm tra lại theo mã mối, bản đồ hàn, yêu cầu và biên bản."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Theo dõi từng mối hàn

> Tách mối hàn mới, mối sửa và các mối còn chờ kiểm theo KT-5.

1. Đọc bản đồ mối hàn được cấp, mã mối gốc, người thực hiện, quy trình và mã phiếu kiểm. Ghép theo lần thực hiện và thời điểm, không suy diễn từ báo cáo lô khác.
2. W21, W22 là hai mối mới. W18 là một lượt sửa. Chỉ W21 có kết quả phù hợp phạm vi KT-5. Giữ lịch sử W18 và lập dòng chờ kiểm lại, không tính thành mối mới thứ ba.
3. Thiếu phiếu hoặc sai lần sửa thì chuyển kỹ sư hàn và QA/QC xác minh. Bàn giao cả mã gốc lẫn các lần sửa để người nhận truy lại, không tự đánh giá chất lượng mối hàn.

## Lệnh Hub

- `weld_history_review` · Lấy sơ đồ hàn, mã mối gốc, lần sửa và phiếu kiểm cùng phạm vi. Giữ nguyên lịch sử từng lần, kể cả lần chưa có kết quả.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R10 · Truy vật liệu hàn theo mối và lượt sửa

Với `weld_history_review`, dùng `source_id` trỏ bản kê `review-r10-v1` với mã tổ `vn-welder`. Đội trưởng nhập thay theo [phụ lục tổ thợ hàn](../vn-foreman/references/crews/vn-welder.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Ghép phiếu cấp và hoàn, giờ, mã thợ, tổ, mối, vật liệu, mã lô, số lượt sửa và báo cáo tương ứng. Cho phép chứng từ chỉ đích danh mối, không tự chọn lô gần giờ nhất.

Bộ nguồn mẫu gồm `shifts`, `passes`, `reports`, `issues`, `returns`, `allocations`.

Ba mối, hai lô cùng khung giờ. Có phiếu chỉ đích danh cho hai mối thì 2 mối truy được, 1 mối chờ. Phiếu của lượt sửa không đổi lô đã ghi của lượt đầu.

Giao danh mục mối, lượt và lô còn thiếu bằng chứng cho kỹ sư hàn và QA/QC. Chỉ xác nhận quan hệ hồ sơ. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
