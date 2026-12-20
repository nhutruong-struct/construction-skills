---
name: crew-shift-handover
description: "Chốt sản lượng theo ca, trừ phần sửa lại và tìm dụng cụ thiếu phiếu trước khi bàn giao cho kỹ sư hoặc kho."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Bàn giao tổ đội và máy cầm tay

> Tổ nhận sáu máy, trả bốn và chuyển ca một. Máy nào còn thiếu phiếu?

1. Đọc số phiếu giao việc, tổ, mã ca, giờ bắt đầu và kết thúc, trục và tầng. Lấy phiếu nhận, trả và xác nhận của tổ nhận ca sau. Không coi phiếu điều chuyển một phía là đã nhận.
2. So nhật ký của tổ với khối lượng đã làm. Ví dụ 32 m² có 4 m² sửa lại thì giữ cả 32 m² để giải trình giờ công, chỉ báo 28 m² mới. Chưa có xác nhận riêng của QA/QC thì để khối lượng nghiệm thu trống.
3. Đối chiếu sáu mã máy với bốn mã đã trả và một mã đã chuyển. Tìm đúng máy thứ sáu, không kết luận mất. Trùng mã, lệch ca hoặc chưa xác định người nhận thì chuyển kho xác minh từng phiếu.
4. Lập hai danh sách riêng. Gửi bản nháp sản lượng cho kỹ sư kiểm và để thủ kho nhận danh sách dụng cụ chờ đối chiếu. Khi có phiếu bổ sung, giữ mã cũ và so dòng thay đổi.

## Lệnh Hub

- `site_transfer_reconcile` · Đối chiếu từng mã máy trên phiếu nhận, trả, chuyển ca và xác nhận bên nhận. Giữ riêng máy chưa có chứng từ cuối ca.
- `site_output_reconcile` · Khớp phiếu giao việc, danh sách tổ, mũi thi công và giờ công. Giữ cả phần sửa lại trong nhật ký, chỉ cộng phần mới vào sản lượng.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## Giao ban của chỉ huy trưởng

Với `site_shift_review`, ghép nhật ký, mặt bằng, tổ, máy và hồ sơ HSE theo ca. Hai tổ cùng xin khu B là một xung đột. Phiếu bàn giao khu B còn thiếu là một việc khác. Tách mũi độc lập để trình chỉ huy trưởng, chỉ chuyển sang `planning_lookahead` khi có căn cứ. Ghi người nhận và việc cần xác minh, không tự điều động.

## Kiểm lại trước khi bàn giao

Chỉ tính phần sản lượng khớp chứng từ theo mã dòng, khu vực, lần sửa và đơn vị. Nếu WK-B4 khác phiếu gốc, tách giờ công có đủ căn cứ và chờ người lập đối chiếu.

## R17 · Phân bổ một biên bản cho nhiều mũi

Với `site_shift_review`, dùng `source_id` trỏ bản kê `review-r17-v1` của `vn-site-manager`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối ca, khu, mã việc, phiếu của tổ, số và dòng biên bản, lần sửa, đơn vị cùng bảng phân bổ đã xác nhận. So cả tổng biên bản và sản lượng từng mũi trước khi lập giao ban.

Bộ nguồn mẫu gồm `fronts`, `certificates`, `allocations`.

Hai mũi làm 30 và 25 m². Biên bản 50 m² chia 28 + 22 thì còn 2 + 3 = 5 m² chờ. Chia 28 + 23 thì vượt 1 m², giữ toàn nhóm đó. Không lấy số bình quân để sửa.

Giao bảng theo mũi, phần chờ và yêu cầu xác minh cho kỹ sư thi công, QA/QC và kế hoạch. Chỉ dùng phần có căn cứ khi cập nhật tuần. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.

## R01 · Chuyển người giữa hai tổ trong một ca

Với `site_output_reconcile`, dùng `source_id` trỏ bản kê `review-r01-v1` của `vn-foreman`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận bảng công hai tổ, mã người đã ẩn danh, mũi, thời điểm và phiếu điều chuyển. Đối chiếu từng khoảng theo giờ địa phương với phiếu. Tách thời gian nghỉ đã ghi khỏi khoảng chưa rõ, không tự phân bổ giờ.

Bộ nguồn mẫu gồm `shifts`, `labor`, `transfers`, `breaks`.

Tổ A ghi 07:00–11:00, B ghi 12:00–16:00. Phiếu chuyển lúc 11:00. Tổng là 8 giờ công, khoảng 1 giờ cần giải trình. Thêm phiếu nghỉ phù hợp thì hết vướng, tổng vẫn 8 giờ. Phiếu chuyển lặp không tăng giờ.

Giao bảng công theo người và danh sách khoảng chưa giải trình cho hai đội trưởng và kỹ sư thi công. Khi sửa phiếu, tính lại cả tổ giao và tổ nhận. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
