---
name: revit-change-reconcile
description: "So hai bản trích Revit theo mã phần tử ổn định, lần sửa, cấp Type hoặc Instance và phạm vi phiếu công việc."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  locale: vi-VN
---

# Kiểm phạm vi thay đổi mô hình

> A17 chỉ giao sửa ba cửa. So hai bản trích để kiểm 15 cửa ngoài phạm vi.

1. Chọn hai bản trích cùng mô hình, đơn vị, bộ lọc và tập phần tử cần kiểm. Đối chiếu phiên bản phiếu giao việc, trường đổi và giá trị mong đợi. Không kết luận nếu bản trích thiếu nhóm chịu ảnh hưởng.
2. A17 chỉ giao đổi 3 trong 18 cửa. Đối chiếu đủ ba mã đích, sau đó kiểm 15 mã còn lại. Thay đổi thông số kiểu dùng chung có thể ảnh hưởng cả nhóm. Ghi riêng trường thay đổi ngoài phiếu.
3. Khi thiếu mã, sai đơn vị hoặc thay đổi ngoài phạm vi, chuyển trưởng nhóm kiểm. Bàn giao danh sách trước/sau có nguồn. Luồng này chỉ đọc hai bản trích và không thực hiện thay đổi trong Revit.

## Lệnh Hub

- `revit_change_reconcile` · Kiểm mã mô hình, phiên bản, danh sách phần tử, cấp kiểu hay từng phần tử và đơn vị. Giữ lại các thay đổi ngoài phiếu để người dựng rà.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R29 · Truy thay đổi mô hình đến khung nhìn và tờ PDF

Với `revit_change_reconcile`, dùng `source_id` trỏ bản kê `review-r29-v1` của `vn-bim-modeler`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhập phiếu thay đổi, mã ổn định của phần tử, quan hệ với khung nhìn hoặc bảng thống kê, danh mục tờ trước và sau, bảng đổi số tờ, PDF và phiếu chuyển. So mã tài liệu, trang, lần sửa và dấu tệp.

Bộ nguồn mẫu gồm `changes`, `objects`, `relations`, `sheets`, `renames`, `exports`.

Đổi 2 trong 10 tờ. Một PDF còn số cũ, một tờ mất khung nhìn. Trả đúng hai tờ và xác nhận tám tờ không đổi. Không nối hai khung chỉ vì trùng tên.

Giao bảng phần tử → khung nhìn → tờ → PDF cho trưởng nhóm dựng hình và điều phối tài liệu. Bản sửa tờ chỉ là đề nghị, không mở hoặc sửa RVT. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
