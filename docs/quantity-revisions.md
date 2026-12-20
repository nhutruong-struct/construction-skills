# Chuỗi phụ lục BOQ và bảo toàn khối lượng khi đổi GUID

Hai bộ kiểm dùng nguồn đã đăng ký trong cùng phạm vi dự án. Gọi `quantity_revisions.review(code, header, tables)` với `R12` hoặc `R14`. Các bảng đầu vào có mã dòng `id` ASCII riêng. Mỗi dòng kết quả ghi `links` tới hồ sơ có liên quan, người nhận và lý do nếu còn chờ. `header.as_of` là ngày chốt dạng `YYYY-MM-DD`. Lần sửa nghiệp vụ ghi trên từng bảng.

## R12 · BOQ gốc, phụ lục và biểu dự thầu

| Bảng | Trường ngoài `id` |
|---|---|
| `boq` | `boq_code, package, area, item_code, spec, unit, revision, issued_on, quantity, unit_price_vnd, record` |
| `addenda` | Các trường của BOQ và `replaces, confirmed` |
| `decisions` | `boq_code, package, area, replaced_revision, candidates, selected_revision, decided_on, decided_by, record, confirmed` |
| `offers` | `boq_code, package, area, item_code, spec, unit, revision, quantity, unit_price_vnd, supplier, record, submitted_on` |

Mỗi mã BOQ tại gói thử có một dòng gốc. Giữ quy cách, khu, đơn vị và mã hàng. Dùng `replaces` để nối tới lần phát hành trước. Phụ lục cần được xác nhận, thuộc dãy ngày phát hành tới ngày chốt và nối được về BOQ gốc. Khi hai phụ lục cùng thay một bản, cần biên bản ghi đủ các ứng viên và lần được chọn. Quyết định phải có ngày từ khi các ứng viên đã phát hành đến ngày chốt. Mỗi báo giá giữ đúng lần phát hành và lượng đã nhận. Dòng hiện hành còn biểu sai sẽ chờ xác minh trước khi đưa sang mua hàng.

Khối lượng nhận số JSON không âm tối đa sáu chữ số thập phân. Đơn giá dùng số nguyên VND trên đơn vị khai, gồm `m`, `m2`, `m3`, `ea`, `kg` hoặc `t`. Nếu tích lượng và giá ra phần lẻ của đồng thì hồ sơ cần quy tắc làm tròn được cấp trước khi dùng.

Mẫu PIPE-A của gói XL-03 theo **240 → 265 → 270 m**, cùng giá 380.000 đồng/m. Giá gốc 91,2 triệu, bản trung gian 100,7 triệu, bản cuối 102,6 triệu. Tăng từ gốc 11,4 triệu, lần cuối 1,9 triệu. Khi PL-02 và một bản cạnh tranh cùng thay PL-01, giữ lịch sử đã khớp tới 265 m và chờ quyết định lựa chọn.

`data.chains` giữ từng lần của từng mã BOQ. `data.procurement` chỉ chuyển dòng đủ căn cứ, có `boq_code, package, item_code, spec, area, unit, quantity, unit_price_vnd, revision, record`. Trong ca đã đối chiếu, PIPE-A là DN100 tại T08, quy cách Ống thép DN100 SCH40, 270 m. Đây là lượng BOQ hiện hành để mua hàng kiểm nhu cầu và nguồn cung, còn lượng đặt mua cần đối chiếu tồn, giao hàng và chứng từ.

## R14 · Nhóm GUID qua hai lần trích

| Bảng | Trường ngoài `id` |
|---|---|
| `before`, `after` | `guid, model_id, model_revision, package, wbs, cost_code, boq_code, area, unit, measure, quantity, record` |
| `groups` | `group_code, kind, model_id, package, wbs, cost_code, boq_code, area, unit, measure, before_revision, after_revision, before_ids, after_ids, prior_cutoff, prior_complete, unit_rate_vnd, rate_record` |
| `mappings` | `group_id, model_id, package, wbs, cost_code, boq_code, area, unit, measure, before_revision, after_revision, before_ids, after_ids, accepted_by, record, confirmed` |
| `certificates` | `group_id, package, wbs, cost_code, boq_code, area, unit, before_revision, record, line_no, quantity, certified_on, confirmed` |

`before_ids` và `after_ids` là mã dòng của hai bảng trích. `guid` là mã đối tượng ổn định, còn `group_id` trỏ mã dòng trong `groups`. `kind` nhận `same`, `rename`, `split`, `merge`, `addition` hoặc `removal`. Khe nhận dạng dùng đúng mô hình, gói, WBS, mã chi phí, BOQ, khu, đơn vị và đại lượng. Mỗi cấu kiện xuất hiện trong một nhóm ở mỗi kỳ. Khi GUID vẫn có mặt ở cả hai kỳ, giữ nó trong cùng nhóm. Dùng `m`, `m2` hoặc `m3` và giữ nguyên quy tắc đo.

Chạy `qto_diff` trên hai bản IFC được cấp nếu có, rồi lấy chênh lệch và GUID từ `delta_id`. Phép so theo GUID có thể trả một dòng bỏ và ba dòng thêm. Bảng chuyển mã có xác nhận của thiết kế mới xác định nhóm tách, gộp hoặc đổi mã. Trong bài mẫu, **12 → 5 + 7 m³** giữ nguyên lượng. Một cấu kiện bổ sung có căn cứ độc lập làm tăng **2 m³**. Thiếu bảng chuyển mã chỉ giữ nhóm 12 m³. Dòng +2 m³ vẫn có thể đối chiếu.

`prior_complete` cho biết sổ nghiệm thu cũ đã đủ tới `prior_cutoff`. Mỗi số biên bản và mã dòng tính một lần. Số đã nghiệm thu cũ giữ riêng trong `prior_accepted_quantity`. Công cụ trả `null` cho lượng mới đã nghiệm thu và giá trị thanh toán đề nghị. Thiết kế, nghiệm thu và thanh toán có nguồn xác nhận riêng.

`data.forecast_changes` giao phần chênh thiết kế có căn cứ và đơn giá hợp lệ tới QS, kế toán trưởng và PM. Mỗi dòng giữ `group_code, package, wbs, cost_code, zone, boq_code, unit, quantity_delta, unit_rate_vnd, delta_vnd, before_revision, after_revision, record, rate_record, source_kind`. Nhóm độc lập +2 m³ trong mẫu có giá dự tính +4 triệu VND tại GOI-A, WBS 1.1, mã KC. Khi cập nhật R20, giữ phần đó trong nguồn dự báo có xác nhận phù hợp. Số đã chi tiếp tục lấy từ chứng từ chi.

## Chạy kiểm

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_quantity_revisions -v
```

[Bộ mẫu](../examples/workbench/quantity_revisions.py) gồm bản chuẩn, bản sai và bản sửa có căn cứ cho từng nghề. Khi có IfcOpenShell, bài kiểm chạy `qto_diff` qua Hub bằng hai IFC giả định trong bộ nhớ rồi đối chiếu lại lượng nhóm. Phần thử dừng ở hồ sơ nháp và phép kiểm ngoại tuyến.
