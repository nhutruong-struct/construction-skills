# Đối chiếu hai lần chốt tiến độ

[Bài toán W30 → W31](project-controls-plan.md#period-audit) · [Mẫu R18](../examples/workbench/period_controls.py) · [Chuỗi lệnh tiến độ](pc-inputs.md) · [Bài kiểm](../tests/test_period_controls.py)

Kỹ sư tiến độ xác nhận hai lần xuất, lịch áp dụng và bộ mới có bao gồm toàn bộ lịch sử hay chỉ có phần phát sinh. QS kiểm cơ sở đo bóc, biên bản và phiếu sửa. Chỉ huy trưởng kiểm quân số, thời gian và tổ dùng chung. Giữ riêng các dòng chưa giải thích được khi chuyển bản nháp cho kỹ sư QLDA và PM.

## Đọc kết quả mẫu

Dự án DEMO, khu B, công việc `001`, WBS `1.1`, BOQ `W01`, khối lượng được giao 1.000 m². W30 chốt 24/07/2026, W31 chốt đến hết ngày 27/07/2026. Ngày rà hồ sơ 31/07 không kéo dài kỳ tính.

| Đại lượng, m² | W30 đã chốt | Phát sinh W31 | Điều chỉnh hồi tố | Cuối W31 |
|---|---:|---:|---:|---:|
| Kế hoạch | 650 | 130 | 0 | 780 |
| Làm mới trước sửa | 600 | 100 | 0 | 700 |
| Làm mới sau sửa T24 | 600 | 100 | −5 | 695 |
| Nghiệm thu | 540 | 90 | 0 | 630 |

Hai dòng làm mới là hai lần tính cùng việc. T24 lần B có 115 m² thay 120 m² lần A. Nếu dẫn nhầm T23, vẫn thấy T27 có 100 m² và BB27 có 90 m². Chưa chuyển số lũy kế để dự báo. Khi có xác nhận đúng T24, phần chờ nghiệm thu đổi từ 70 xuống 65 m². Phần còn thi công đổi từ 300 lên 305 m². Với 80 giờ công đã kiểm của W31, năng suất là 100 / 80 = 1,25 m²/giờ công. Số giờ cần đổi từ 240 lên 244. Việc sửa phiếu tuần trước không làm thay đổi năng suất của tuần này.

## Chuẩn bị nguồn

`project_controls_reconcile_periods` nhận `source_id` của bản kê có `profile` bằng `review-r18-v1` và vai trò `vn-planning-engineer`. Mỗi bảng có mã nguồn, dấu nội dung, lần sửa và quyền đọc. Mỗi dòng có `id` duy nhất trong bảng. Các trường mã như `TaskUID` là chuỗi để giữ số 0 đầu. Dùng định dạng ngày, giờ và số của [bộ đọc tiến độ](pc-inputs.md).

| Bảng | Trường và đối chiếu |
|---|---|
| `periods` | Hai dòng có `id`, `project`, `revision`, `baseline_id`, `utc_offset`, `period_start`, `as_of`. Kỳ đầu có `history=full` và mã `checkpoint`. Kỳ sau dẫn lại mã này bằng `previous` và lần xuất cũ bằng `previous_revision`. |
| `tasks` | Hai bản trích Tasks có WBS, ngày cơ sở, ngày thực tế, lịch `CalendarUID`, lần sửa lịch `CalendarRevision`, mã việc, vị trí, BOQ, đơn vị và `Approved`. Bản cũ cần bốn số chốt `planned`, `actual`, `accepted`, `rework` để kiểm ngược chứng từ. |
| `uid_map` | `from_uid`, `to_uid`, `from_export`, `to_export`, `confirmed_by`. Nếu UID ổn định có thể dùng bảng rỗng. Đổi UID chỉ nhận liên kết một đối một có xác nhận. |
| `plan` | Dòng PlanByDay theo ngày, ca và `Planned`. Giữ nguyên lịch sử kế hoạch khi so cùng đường cơ sở. |
| `diary` | Dòng Progress có `Ticket`, ngày, ca, `Gross`, `Rework`. Phần mới bằng tổng trừ làm lại. |
| `acceptance` | Dòng Accepted có `Record`, ngày, `Accepted`. Kiểm lũy kế đến ngày biên bản. |
| `hours` | Dòng Assignments của kỳ mới, kèm `Capacity` và `HourUnit=h`. Dùng `ActualHours` theo phân công và kiểm thời gian, số người, ca chồng nhau. Không lấy thời lượng còn lại của việc làm giờ công. |

Trừ `periods` và `uid_map`, các dòng đều có `period` trỏ tới kỳ, `export` khớp lần xuất và bốn khóa `TaskUID`, `BOQ`, `Area`, `Unit`. Kỳ mới khai `history=full` khi cả ba bảng khối lượng đã chứa toàn bộ lịch sử. Kiểm từng chứng từ cũ xuất hiện đúng một lần sau loại trùng. Với `history=delta`, giữ chứng từ cũ đã khớp số chốt rồi nối phần mới. Khi nguồn có phạm vi khác nhau, chuẩn hóa về cùng phạm vi trước khi ghép. Thiếu bản chốt hoặc chưa rõ phạm vi thì chỉ đọc các số trong kỳ có chứng từ.

Từng phiếu hay biên bản ghi `Mode=delta`, `Revision` của chính chứng từ và lượng phát sinh. Nếu thay phiếu, giữ mã, vị trí, ngày, ca, ghi lần sửa khác, `replaces` theo dạng `T24@A` và `confirmed_by` dẫn biên bản xác nhận. Không chọn bản thay thế theo thứ tự dòng. Bản sao trùng toàn bộ nội dung có mã dòng khác chỉ tính một lần. Hai dòng cùng mã nhưng khác nội dung trong một lần xuất phải trả lại.

## Dùng kết quả

- Xem `data.lines` theo BOQ, `data.corrections` để tra lại lượng trước, sau và hai dòng gốc. `ready` cho biết đã nối được khối lượng, `hours_ready` cho biết có năng suất quan sát. Không cộng gộp các BOQ khác đơn vị. Nhiều BOQ thì đọc số riêng trên từng dòng.
- `data.opening_inputs` chứa năm bảng đã kiểm ở kỳ trước. Kỳ mới dùng `data.schedule_inputs` cho Tasks, Resources và Assignments, cùng `data.progress_inputs` cho Quantities, PlanByDay, Progress và Accepted. Lưu từng bảng dưới mã nguồn mới trong đúng dự án. Gọi `project_schedule_import`, `progress_quantity_track`, rồi `labor_capacity_review` với mã kết quả thực nhận. Không dùng lịch sử lần nữa làm số cộng đầu kỳ.
- Chỉ các dòng khối lượng đã ghép đủ mới đi tiếp. Thiếu giờ hoặc tổ có phân công đang vướng thì giữ dự báo chờ kiểm. Khi đổi lịch, đường cơ sở, WBS, khối lượng được giao hoặc tách, gộp UID, cần lập lại căn cứ so sánh. Mỗi BOQ trong khu gắn với một công việc. Dùng bộ riêng nếu dòng kiểm cần hơn 500 tham chiếu.

Bộ kiểm dùng bản trích giả trong kho cục bộ. Không đọc MPP, không ghi ngược MS Project hoặc Excel. Đối chiếu đúng phiên bản tại đơn vị vẫn cần người lập tiến độ và bản sao được phép dùng.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_period_controls tests.test_evidence_period
```
