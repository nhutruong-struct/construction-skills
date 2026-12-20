---
name: masonry-shift-output
description: "Đo diện tích gộp, khấu trừ ô mở và tách phần sửa lại trước khi chuyển phiếu sản lượng cho kỹ sư thi công."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Ghi sản lượng xây và trát trong ca

> Tính diện tích trát mới M12 sau khi trừ ô cửa và ghi riêng phần sửa M09.

1. Xác minh vị trí, mặt tường, phạm vi trát, số đo và đơn vị. Kiểm ô mở có thuộc đúng tường và có bị tính lặp không. Xin quy tắc khấu trừ của gói công việc.
2. M12 có 24 m² gộp, theo quy tắc được giao trừ 3 m² còn 21 m² mới. M09 sửa 2 m² để riêng. Không lấy số này làm khối lượng thanh toán.
3. Nếu thiếu quy tắc, giữ diện tích gộp, để trống diện tích sau khấu trừ và chuyển kỹ sư xác nhận. Khi có bản sửa, ghi lại mã tường chịu ảnh hưởng và đối chiếu riêng phiếu thay thế.

## Lệnh Hub

- `site_output_reconcile` · Đọc phiếu đo, mã tường, ô mở và quy tắc khấu trừ. Khi thiếu quy tắc, chỉ giữ diện tích gộp. Tách phần sửa khỏi sản lượng mới.

Chỉ dùng nguồn đã được phép đọc trong cùng dự án. Đọc các dòng cần xử lý bằng `read_report` với `report_id`. Mở `result_id` để xem số liệu và nguồn đầy đủ, `csv_id` để đối chiếu từng dòng hoặc `workbook_id` nếu có Excel. Kết quả là bản nháp chờ người kiểm.

## R07 · Tách đoạn tường xây khỏi hai mặt trát

Với `site_output_reconcile`, dùng `source_id` trỏ bản kê `review-r07-v1` với mã tổ `vn-mason`. Đội trưởng nhập thay theo [phụ lục tổ thợ nề](../vn-foreman/references/crews/vn-mason.md). Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nối mã đoạn tường vật lý, tầng, trục, phòng hai phía, mặt, công tác, quy tắc trừ ô và lần sửa. Chỉ gộp khi có bản đối chiếu xác nhận đó là cùng một đoạn.

Bộ nguồn mẫu gồm `walls`, `work`, `wall_links`, `openings`, `rules`.

Hai phòng cùng báo đoạn M18 10 m². Mỗi phía có 10 m² trát. Kết quả xây 10 m² và trát 20 m², tách hai công tác. Thiếu liên kết đoạn thì giữ phần xây chờ, vẫn kiểm riêng hai mặt trát có căn cứ.

Giao bảng theo đoạn xây và từng mặt hoàn thiện cho đội trưởng xây trát, kỹ sư thi công và QS. Bản sửa ô cửa phải chỉ rõ mặt bị ảnh hưởng. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
