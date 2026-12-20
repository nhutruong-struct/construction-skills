---
name: mep-installation-handover
description: "Kiểm khối lượng tuyến lắp đặt, số điểm và phiếu thử theo mã tuyến, khu vực và phiên bản bản vẽ."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  locale: vi-VN
---

# Bàn giao tuyến cơ điện

> Đối chiếu tuyến ống N3 và bốn điểm điện E3 với phiếu thử.

1. Lấy mã hệ, mã tuyến hoặc điểm, tầng, trục và lần sửa bản vẽ. Đối chiếu phạm vi lắp với phiếu thử. Tách số đo theo m và số điểm đấu nối.
2. Tuyến N3 đã lắp 12 m có phiếu cùng mã. E3 có 4 điểm nhưng phiếu ghi E2, cần xác minh. Không lấy phiếu tuyến bên cạnh hoặc cộng 12 với 4.
3. Giao kỹ sư cơ điện và QA/QC danh sách tuyến đã lắp, tình trạng thử và xác nhận nghiệm thu riêng. Phiếu chưa khớp cần đối chiếu trước khi chốt, không tự cho phép vận hành.

## Lệnh Hub

- `site_evidence_review` · Ghép mã tuyến, vị trí, bản vẽ và phiếu thử. Giữ riêng mét ống và số điểm. Chuyển phiếu sai tuyến cho kỹ sư cơ điện và QA/QC.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R08 · Theo dõi thiết bị chuyển phòng theo số sê-ri

Với `site_evidence_review`, dùng `source_id` trỏ bản kê `review-r08-v1` với mã tổ `vn-mep-installer`. Đội trưởng nhập thay theo [phụ lục tổ điện nước](../vn-foreman/references/crews/vn-mep-installer.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Kết nối phiếu xuất kho, mã thiết bị, sê-ri, ảnh nhãn đã được xác nhận, phòng, thời điểm lắp hoặc chuyển và phiếu thử tương ứng. Giữ lịch sử từng vị trí.

Bộ nguồn mẫu gồm `shifts`, `stock`, `placements`, `transfers`, `tests`.

Hai phòng cùng ghi SN01, chưa có phiếu chuyển. Báo 2 dòng chờ cho 1 sê-ri. Có phiếu chuyển hợp lệ thì chỉ còn 1 vị trí hiện tại. Phiếu thử ở phòng cũ không tự có hiệu lực tại phòng mới.

Giao danh sách thiết bị, vị trí và phiếu thử cần đối chiếu cho kỹ sư cơ điện, QA/QC và bộ phận vận hành. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
