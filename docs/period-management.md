# Chốt giao ban, theo việc sau họp và giải trình dự báo

Ba bộ kiểm ngoại tuyến phục vụ [R17, R19 và R20](roles-management-plan.md). Mỗi kết quả giữ mã dòng đã dùng, người nhận và việc còn chờ. Dữ liệu dưới đây là giả định.

## Hợp đồng gói

`servers.period_management.review(code, header, tables)` nhận `R17`, `R19` hoặc `R20`. Lớp kho kiểm phạm vi, quyền, lần sửa và nguồn của gói. Trong worker, `header.as_of` là ngày chốt `YYYY-MM-DD`. Lần sửa của bảng nghiệp vụ và chứng từ nằm trên chính các dòng, độc lập với lần sửa của gói.

Mỗi bảng là danh sách đối tượng JSON, tối đa 512 dòng. Giữ `id` ASCII duy nhất trong mỗi bảng. Mã số, mã dòng và lần sửa dùng chuỗi. Số lượng nhận số JSON không âm, tối đa sáu chữ số thập phân. Tiền nhận số nguyên VND. Dùng `null` khi trường tương ứng cho phép ghi chưa biết. Danh sách không có dòng dùng `[]`.

Mỗi dòng đầu ra có `subject`, `rule`, `outcome`, `detail`, `recipient` và `links`. Mỗi liên kết chứa tên bảng và mã dòng thực đã đối chiếu. `summary` lấy số từ các nhóm và dòng đủ căn cứ theo từng nghiệp vụ. Phần `data` giữ chi tiết bàn giao và số cần tính tiếp.

## R17 · Phân bổ biên bản giữa các mũi

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `fronts` | `work_day, shift, zone, work_id, work_revision, unit, reported, crew_ref` |
| `certificates` | `work_day, accepted_on, shift, record_no, line_no, issue, unit, accepted, confirmed` |
| `allocations` | `certificate_id, certificate_issue, front_id, work_day, shift, zone, work_id, work_revision, unit, quantity, record, confirmed` |

`crew_ref` xác định đúng một dòng nhật ký tổ. `record` dẫn đến dòng phụ lục phân bổ kèm mã và vị trí. Mỗi mũi trong gói, hiểu là một phần việc rời ở một ngày và ca, ghép đúng một dòng phân bổ. Ngày nghiệm thu nằm từ ngày làm của mũi đến ngày chốt. Nếu một mũi nhận nhiều biên bản, tách thành các phần việc có mã và sản lượng riêng theo hồ sơ đã xác nhận. Giữ `m`, `m2`, `m3`, `ea`, `kg` và `t` riêng.

Tổng phân bổ phải khớp biên bản và mỗi phần phải nằm trong sản lượng của mũi. Khi một phần sai, giữ cả dòng biên bản và các mũi dựa vào đó. `data.fronts` giữ sản lượng báo cùng các giá trị đã phân bổ và chờ đối chiếu. Để trống phần phụ thuộc khi thiếu căn cứ. `data.by_unit` ghi riêng sản lượng báo, phân bổ đã xác minh, phần chưa có biên bản trong các mũi khớp và sản lượng đang giữ.

Hai mũi M01 và M02 báo 30 và 25 m². Biên bản BB50 có 50 m². Phân 28 + 22 còn 2 + 3 = 5 m² chờ. Phân 28 + 23 vượt 1 m² và giữ 55 m² sản lượng thuộc hai mũi. BB10 của mũi độc lập vẫn phân được 10 m². Phụ lục PB-02 xác nhận lại 29 + 21 thì còn 1 + 4 = 5 m² chờ. Kỹ sư thi công và QA/QC kiểm trước khi chuyển phần đủ căn cứ cho kế hoạch.

## R19 · Việc sau họp và lịch sử giao nhận

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `meetings` | `record, issue, held_on, chair, confirmed` |
| `rfis` | `code, status, drawing_id, drawing_revision, reply_revision, reply_on, response` |
| `actions` | `meeting_id, meeting_issue, decision_line, rfi_id, drawing_id, drawing_revision, owner, due_on, reviewer, depends_on` |
| `handoffs` | `action_id, from_owner, to_owner, assigned_on, due_on, record, confirmed` |
| `completions` | `action_id, meeting_id, meeting_issue, decision_line, drawing_id, drawing_revision, completed_on, recipient, checked_by, record, confirmed` |

RFI dùng `open` hoặc `answered`. Mã và lần sửa bản vẽ trên việc nhận hai giá trị `null` khi việc đó độc lập với thay đổi bản vẽ. `depends_on` chứa mã việc cần hoàn thành trước, hoặc `[]`. Xác nhận hoàn thành phải khớp người nhận, người kiểm, dòng biên bản và bản vẽ liên quan. Thời điểm hoàn thành phải từ ngày họp, ngày chuyển giao đã áp dụng và ngày phản hồi cần thiết trở đi. Việc phụ thuộc chỉ hoàn thành sau khi có căn cứ cho các việc trước nó.

Khai `owner: null` khi biên bản ghi chưa có người nhận. Mỗi phiếu chuyển chỉ áp dụng cho một việc và một ngày. `from_owner` phải khớp người đang giữ việc. `due_on: null` trên phiếu giữ nguyên hạn. Ghi `record` gồm mã giấy tờ và vị trí riêng khi một biên bản có nhiều dòng giao việc. `recipient_history` giữ từng lần chuyển đã xác minh.

Ba việc CV01–CV03 cùng nối RFI-17 đã trả lời. CV01 có xác nhận, CV02 vẫn quá hạn, CV03 chờ phân người nhận. Báo hai việc mở. Khi S-05 đổi sang R03, chỉ CV01 phải kiểm lại. CV04 thuộc RFI khác vẫn hoàn thành. Bản phản hồi PH-17B và xác nhận XN-01B đưa CV01 về trạng thái hoàn thành sau đối chiếu. Trưởng điều phối chuyển việc cho người đang nhận hoặc chủ trì họp.

## R20 · Chênh dự báo và số đã chi

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `comparisons` | `before_id, after_id, payment_complete` |
| `forecasts` | `package, wbs, cost_code, zone, issue, period, cutoff, unit, price_basis, actual, remaining` |
| `events` | `comparison_id, before_id, after_id, before_issue, after_issue, package, wbs, cost_code, zone, unit, price_basis, kind, bucket, amount, record, record_line, approved_on, confirmed` |
| `payments` | `comparison_id, package, wbs, cost_code, zone, unit, amount, receipt, receipt_line, paid_on, confirmed` |

Trỏ hai ảnh chốt cùng gói, WBS, mã chi phí, khu, VND và cơ sở giá. Ngày chốt trước phải nhỏ hơn ngày chốt sau. Phần chênh thực tế và còn lại mỗi bên đều phải truy được đến chứng từ đủ điều kiện. Mỗi cặp mã chứng từ và dòng chi chỉ tính một lần.

- Với `remaining_to_actual` hoặc `actual_to_remaining` đặt `bucket: null`. Chuyển cùng số tiền giữa hai cột, chênh ròng bằng 0.
- Với `increase` hoặc `decrease` ghi `bucket: "actual"` hoặc `"remaining"` và số tiền dương. `approved_on` là ngày xác nhận đưa chứng từ vào kỳ, sau ngày chốt cũ và tới ngày chốt mới. Có thể giữ chứng từ gốc cũ để kiểm khoản điều chỉnh hồi tố được chấp nhận trong kỳ mới.
- `payment_complete: true` xác nhận sổ chi tiền đầy đủ tới ngày chốt sau. Kết quả tách `paid_before_vnd`, `paid_between_vnd`, `paid_after_vnd` khỏi chi phí thực tế. Khi sổ chưa đủ, giữ trống các số kỳ và cho xem tổng chứng từ chi đã xác minh nếu có.
- Khi thiếu giải trình, số chênh quan sát của từng gói vẫn hiện trong dòng. Tổng `net_change_vnd` của báo cáo chỉ có khi mọi so sánh đủ căn cứ. `verified_net_change_vnd` cộng riêng các gói đã xác minh.

K5 ghi 6 + 4,5 = 10,5 tỷ đồng. Chứng từ chuyển 0,5 tỷ làm K6 ghi 6,5 + 4 = 10,5 tỷ. Sau khi BB-PS xác nhận thêm 0,2 tỷ còn lại, K6 là 10,7 tỷ. Số đã chi trong kỳ vẫn 50 triệu đồng theo CT-06. QS và kế toán trưởng đối chiếu trước khi chuyển PM.

## Đối chiếu độc lập

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_period_management -v
(30 - 28) + (25 - 22)
(28 + 23) - 50
(6500000000 + 4200000000) - (6000000000 + 4500000000)
```

[Mẫu thử](../examples/workbench/period_management.py) cung cấp hồ sơ chuẩn, hồ sơ sai và hồ sơ sửa có căn cứ cho mỗi vai trò.
