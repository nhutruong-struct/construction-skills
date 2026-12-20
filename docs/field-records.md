# R01–04 · Bàn giao hiện trường theo giờ và lần sửa

[Ca thử giả định](../examples/workbench/field_records.py) · [Bộ kiểm](../servers/field_records.py) · [Kiểm hồi quy](../tests/test_field_records.py)

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest tests.test_field_records
& $py -B -m examples.workbench.assignments --role R01
```

Dùng `site_output_reconcile` với gói `review-r01-v1` hoặc `review-r02-v1`, `qa_test_trace` với `review-r03-v1`, `hse_roster_reconcile` với `review-r04-v1`. Đối số `source_id` trỏ tới bản kê gồm bảng, phạm vi, lần sửa, quyền đọc và dấu SHA-256. Mỗi dòng có `id` duy nhất trong bảng. `ref` định danh chứng từ và dòng, bao gồm lần sửa. Hai bản nhập khác `id` nhưng cùng `ref` và cùng nội dung chỉ được dùng một lần. Trùng căn cứ nhưng khác nội dung phải đối chiếu lại. Xem `links` và `evidence_rows` để lần lại dòng nguồn. `pending` đếm số dòng kết quả còn chờ, khác với số lượng vật chất chờ biên bản.

Giờ địa phương ghi đến phút, có ngày và độ lệch múi giờ như `2026-07-24T11:00:00+07:00`. Ca đêm ghi rõ ngày kế tiếp. Mỗi khoảng gồm thời điểm đầu và dừng ngay trước thời điểm cuối. Chỉ dùng ca dương, tối đa 24 giờ, mỗi ca một mã trong gói. `as_of` là ngày chốt, kể cả ngày này. Bảng `shifts` lưu `id, start, end`, thêm `briefing_at, topic` cho R04. Quy ước mã người là P hoặc P- theo sau bằng chữ số. Chỉ nhập mã thay thế nhất quán, không nộp tên, số điện thoại, ảnh hoặc dữ liệu sinh trắc.

## R01 · Hai bảng công và phiếu chuyển tổ

- `labor` ghi `ref, person_id, shift, crew, front, start, end`. `transfers` ghi `ref, person_id, shift, from_crew, to_crew, from_front, to_front, at, received_at, confirmed`. `breaks` ghi `ref, person_id, shift, transfer_ref, start, end, received_at, confirmed`.
- P2 ghi TO-A tại B4 từ 07 đến 11 giờ và TO-B tại B5 từ 12 đến 16 giờ. MOVE-2 ghi lúc 11 giờ. Tổng P2 là 480 phút. Bản thiếu phiếu nghỉ để riêng 60 phút từ 11 đến 12 giờ. REST-03 nhận lúc 17 giờ 10 xác nhận khoảng nghỉ, P2 vẫn có 8 giờ công. P9 có 2 giờ độc lập, tổng bảng 10 giờ.
- Xem `data.people` theo người và ca, `data.crew_minutes` theo tổ. Tính thời gian chưa giải trình giữa các khoảng công, không tự điền đầu hoặc cuối ca. Thiếu phiếu chuyển vẫn giữ số giờ có căn cứ trong bảng công. Giờ chồng nhau giữ chờ cả nhóm người và ca liên quan. Chuyển cho hai đội trưởng và kỹ sư thi công đối chiếu.

## R02 · Hiệu lực bản vẽ và biên bản nhận muộn

Khóa vị trí gồm `wbs, level, front, opening, sheet`. Mẫu dùng 2.1.04, T04, B4, LO-B4, BV-04.

| Bảng | Trường ngoài mã, dòng chứng từ và khóa vị trí |
|---|---|
| `issues` | `issue, width, width_unit, received_at, effective_at, confirmed_at, confirmed, authorization` và `replaces` cho lần sửa sau |
| `diary` | `crew, shift, start, end, issue, width, width_unit, quantity, rework, unit`. Khối lượng báo gồm phần làm lại |
| `inspections` | `work_id, shift, issue, record, line, revision, at, received_at, documented, accepted, unit, confirmed`. Bản thay phải dẫn `replaces` tới `ref` trước và có `authorization` |

Bộ thử dùng kích thước mm và sản lượng m². R03 nhận 11 giờ, tăng ô B4 từ 500 lên 520 mm. Chưa có xác nhận giờ áp dụng thì cả WK-B4-1 và WK-B4-2 chờ, B5 vẫn có 5 m². Xác nhận 17 giờ cho áp dụng lúc 18 giờ giữ nguyên R02 trong ca. Dòng đi qua giờ hiệu lực phải tách theo hồ sơ.

Hai dòng B4 làm mới 18 + 10 m², làm lại 2 + 2 m². Cộng 5 m² B5 được 33 m² mới. BB-12-B nhận 17 giờ 30 theo DC-12 thay BB-12-A, nâng phần có biên bản từ 28 lên 30 m². Bản mới ghi nhận 29 m² được nghiệm thu và 3 m² chưa có biên bản. Có biên bản và được nghiệm thu là hai cột khác nhau. Xem `data.work`, `data.changes`, `data.blocked` và `data.inspection_pending` trước khi chuyển quản lý hồ sơ, chủ trì thiết kế và chỉ huy trưởng.

Ngày nhận, giờ hiệu lực và giờ xác nhận phải được kiểm riêng. Nếu xác nhận đến sau giờ bắt đầu công việc chịu ảnh hưởng, giữ dòng chờ. Trùng tổ, vị trí, công tác và khoảng giờ nhưng khác phiếu cần làm rõ cả hai dòng. Bản nhập lặp y nguyên chỉ tính một lần. Công việc khác ô hoặc tiếp nối ở giờ kết thúc được xét riêng.

## R03 · Phiếu thí nghiệm thay thế

- `samples` xác định `sample_code, batch, lot, level, front, indicator, unit, age_days, sampled_at, itp, itp_issue`. Mã dòng mẫu tách riêng với mã in trên mẫu để có thể dùng lại mã in ở đợt khác.
- `tests` dẫn `sample_id`, lặp đúng thông tin mẫu, chỉ tiêu, đơn vị và tuổi. Khai `report, revision, value, tested_at, received_at`. Bản thay cần `replaces, replaces_revision, confirmed, authorization, confirmed_at`. Tuổi trong bài thử là chênh ngày lịch địa phương.
- `citations` chỉ rõ `record, record_revision, at, sample_id, report, report_revision` cùng thông tin mẫu. Trường `dossier` là kết quả `qa_inspection_dossier`, `site` là trích dòng biên bản, phép đo và vòng kiểm từ `site_evidence_review`. Mẫu dùng mã phiếu yêu cầu trùng mã biên bản và vùng T04-B. Bài kiểm gọi lại hai lệnh để so các trường. Với dữ liệu tự nhập, chỉ kiểm được nội dung hai bản trích trong gói.
- M01 đợt DOT-1, LOT-1 ở B4 có TN1 ghi 29,8 MPa, TN2 ghi 30,4 MPa cùng tuổi 28 ngày. Chỉ sau xác nhận QC-02 mới có chênh +0,6 MPa và hai mã BB-11, BB-12 trong `data.recheck_records`. Giữ cả hai phiếu trong `data.history`. Sai lô, tuổi, đơn vị hoặc thiếu xác nhận thì giữ chờ. M02 ở B5 được kiểm riêng. Chuyển phòng thí nghiệm, trưởng QA/QC và tư vấn giám sát rà hồ sơ. Chênh số đo không quyết định chất lượng.

Khi viện dẫn phiếu thay thế, đối chiếu cả thời điểm kiểm số đo và thời điểm lập biên bản với giờ xác nhận phiếu. Một trong hai sớm hơn giờ xác nhận thì chưa đủ căn cứ. Việc cập nhật biên bản sau đó không làm thay đổi thời điểm kiểm ban đầu.

## R04 · So hai chiều tại giờ phổ biến

Dùng lại `labor`, `transfers` và `shifts`. Hai bảng `briefings` và `handoffs` ghi `ref, person_id, shift, crew, front, at, topic`. Căn cứ của tổ nhận có thêm `transfer_ref, confirmed`. So danh sách với người có ghi giờ công tại đúng mốc phổ biến của ca. Kiểm riêng mã người thay đổi tổ hoặc mũi, thời điểm nhận và chủ đề. Không dùng phiếu của tổ giao thay cho tổ nhận.

Sổ S1 có 16 dòng, một bản nhập lặp nên có 15 mã. Bảng công lúc 07 giờ có 15 mã, chung 14. P15 chỉ có trên danh sách dự, P16 chỉ có trên bảng công. Bản PB-01-15B xác nhận P16. Đối chiếu riêng RC-01 tại B5 của P2 lúc 12 giờ. Xem `data.sessions` và `data.moves`, chuyển chênh lệch cho cán bộ HSE và đội trưởng. Kết quả là bản đối chiếu giấy tờ, không cấp phép làm việc hay chỉ dẫn vận hành.
