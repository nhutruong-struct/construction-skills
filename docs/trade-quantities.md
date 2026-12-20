# Giao ca máy, phụ kiện cốp pha và khối lượng xây trát

`trade_quantities.review(code, header, tables)` chạy ba bộ kiểm R05, R06 và R07 trong kho ngoại tuyến. Gói chung giữ phạm vi, lần sửa và quyền đọc nguồn. Worker dùng ngày chốt `header.as_of` và đọc các bảng dưới đây. Mỗi dòng có `id` ASCII riêng. Kết quả trả mã dòng đã dùng trong `links`, lý do chờ và người nhận.

Số lượng là số JSON không âm, tối đa sáu chữ số thập phân. Hộp, cái và tỷ lệ cái/hộp dùng số nguyên. Dùng thời điểm ISO 8601 có múi giờ và cùng múi giờ của ca khi đối chiếu. Bản thử ở múi giờ UTC+07:00 có S1 từ 07:00 đến 16:00 ngày 24/07/2026, S2 từ 20:00 ngày 24/07 đến 04:00 ngày 25/07 và S3 bắt đầu lúc 04:00 ngày 25/07.

## R05 · Phiếu cấp và trả nhiên liệu

| Bảng | Trường ngoài `id` |
|---|---|
| `shifts` | `shift_id, start_at, end_at, boundary, record` |
| `machine_logs` | `machine_id, area, shift_id, log_revision, meter_start_h, meter_end_h, record` |
| `fuel_tickets` | `machine_log_id, machine_id, area, shift_id, log_revision, occurred_at, ticket_no, line_no, ticket_revision, quantity, unit, direction, record, recipient, confirmed` |

`boundary: "start_inclusive"` tính giờ bắt đầu và loại giờ kết thúc. Phiếu đúng 04:00 được ghép S3. Hai ca cùng máy nếu chồng giờ sẽ giữ phiếu của máy đó. Phiếu cần khớp mã máy, khu, ca và lần sửa nhật trình; `direction` dùng `issue` hoặc `return`, `unit` là `L`. Bản sao giống nhau của cùng số phiếu và dòng chỉ tính một lần. Dòng có dữ liệu khác giữ chờ chứng từ gốc.

Mẫu MX06 S2 có 40 L cấp và 5 L trả. Phiếu P-20 thực ghi MX08 tại B5. Nếu trỏ vào nhật trình MX06 tại B4, giữ riêng 20 L chờ điều phối cơ giới và thủ kho đối chiếu. Phiếu 8 L lúc 04:00 thuộc S3. `data.totals_by_machine_shift` tách lượng đã xác minh và dòng còn chờ. Số lít ròng là cấp trừ trả của hồ sơ đã khép, còn mức tiêu hao cần phép kiểm riêng.

## R06 · Hộp nguyên, phụ kiện lẻ và quy cách theo lô

| Bảng | Trường ngoài `id` |
|---|---|
| `lots` | `lot_id, item_code, spec, area, shift_id, lot_revision, start_at, end_at, opening_ea, complete, record` |
| `labels` | `lot_id, item_code, spec, lot_revision, effective_from, effective_until, pieces_per_box, from_unit, to_unit, record, confirmed` |
| `movements` | `lot_ref, lot_id, item_code, spec, area, shift_id, lot_revision, occurred_at, ticket_no, line_no, direction, condition, quantity, unit, record, recipient, confirmed` |
| `counts` | `lot_ref, lot_id, item_code, spec, area, shift_id, lot_revision, counted_at, quantity, unit, record, counted_by, confirmed` |

`lot_ref` trỏ mã dòng lô tại đúng vị trí và ca. Ghi `complete: true` khi đã nhận đủ sổ giao nhận và số cái đầu ca. Quy đổi hộp nguyên `sealed` từ `box` sang `ea` chỉ khi có một nhãn hiệu lực cho đúng lô, mã, quy cách và lần sửa. Ngày bắt đầu nhãn được tính, ngày kết thúc bị loại, `null` cho nhãn chưa có ngày hết. Với hộp mở `opened` hoặc phụ kiện lẻ `loose`, dùng `ea` đã đếm. Phiếu `receipt` cộng, phiếu `return` trừ theo thứ tự thời điểm. Phiếu kiểm đếm phải cùng lô và không sớm hơn các lần giao nhận đã ghi.

LOT50 có ba hộp nguyên, nhãn 50 cái/hộp và sổ 150 cái. Đếm 148 thì thực đếm trừ sổ bằng −2 cái. Khi thiếu nhãn, giữ 3 hộp và 148 cái, để trống số quy đổi và chênh. LOT40 ở B5 dùng nhãn 40 cái/hộp riêng. Đội trưởng cốp pha và thủ kho nhận bảng đối chiếu theo lô và vị trí.

## R07 · Một đoạn xây và hai mặt trát

| Bảng | Trường ngoài `id` |
|---|---|
| `walls` | `wall_id, level, axis, area, room_a, room_b, drawing_revision, record, confirmed` |
| `work` | `wall_id, level, axis, area, drawing_revision, work_day, shift_id, room, activity, face, stage, unit, gross_m2, openings_complete, rule_id, ticket_no, line_no, record, confirmed` |
| `wall_links` | `wall_id, level, axis, area, drawing_revision, work_day, shift_id, stage, work_ids, record, confirmed` |
| `openings` | `wall_id, level, axis, area, drawing_revision, opening_id, unit, quantity, applies_to, record, confirmed` |
| `rules` | `activity, method, minimum_m2, unit, drawing_revision, record, confirmed` |

Ghi `activity: "build"` với `face: null` cho đoạn xây, hoặc `"plaster"` với mặt `A` hay `B`. Dùng `stage: "new"` cho lượng mới và `"rework"` cho làm lại. Khi hai phòng cùng kê một đoạn xây, cần liên kết đã xác nhận theo các mã dòng `work_ids`, cùng ngày, ca, khu, trục và lần sửa. Tách từng mặt trát. Ô mở ghi `applies_to` bằng các mã `build`, `A` hoặc `B` thực sự chịu ảnh hưởng. `method` nhận `all`, `none` hoặc `at_least` với ngưỡng `minimum_m2` do hồ sơ cung cấp.

M18 tại B4 có diện tích gộp 12 m² và ô mở 2 m². P401 và P402 cùng báo xây, sau khi khớp liên kết chỉ tính 10 m² xây. Hai mặt trát mỗi mặt 10 m², tổng 20 m². Khi thiếu liên kết, giữ phần xây M18 chờ, hai mặt trát và 8 m² xây của M19 ở B5 vẫn được kiểm. Đội trưởng, kỹ sư thi công và QS nhận kết quả theo đoạn và mặt.

## Chạy kiểm

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_trade_quantities -v
```

[Các hồ sơ giả định](../examples/workbench/trade_quantities.py) có bản chuẩn, bản sai và bản sửa có căn cứ. Bản tổng hợp phục vụ đối chiếu giao ca. Quyết định vận hành máy và sử dụng vật tư thuộc người có thẩm quyền.
