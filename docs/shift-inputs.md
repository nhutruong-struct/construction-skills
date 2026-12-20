# Đối chiếu sản lượng, dụng cụ và hồ sơ qua ca công trường

Ba lệnh đọc bản trích JSON trong kho dự án. Kết quả dùng để soát nhật ký và chuẩn bị bàn giao cho đội trưởng, kỹ sư thi công, QA/QC và HSE. `DA_DOI_CHIEU` ghi nhận dữ liệu phù hợp với hồ sơ đã cấp. `CHO` chỉ ra việc cần bổ sung và người nhận. Kết luận nghiệm thu, cho phép làm việc và xử lý sự cố thuộc người phụ trách có thẩm quyền.

## Gói đầu vào

Mỗi lệnh nhận `{ "source_id": "mã-tệp-đã-đăng-ký" }` với mã ASCII. Tệp đó khai báo `profile`, `role_id`, `scope`, danh sách mã vị trí `areas`, `work_day`, `as_of`, mã `shift` và `sources`. `work_day` là ngày ca bắt đầu. `as_of` là ngày chốt kiểm tra và có thể muộn hơn `work_day`. Dùng `YYYY-MM-DD` cho ngày và ngày giờ ISO 8601 kèm múi giờ khi có thời điểm.

Trong `sources`, mỗi dòng có `source` (mã tài liệu), `revision` (lần sửa), `asset_id` và `digest`. Để đối chiếu tệp gốc đã đăng ký, ghi `asset_id` và SHA-256 do `inspect_asset` trả về. Với bản trích đã nhúng nguyên trong gói, khai báo mã tài liệu và lần sửa, đặt cả `asset_id` và `digest` bằng `null`. Trường hợp đó chỉ có thể đối chiếu đến bản trích trong gói. Một mã tài liệu có nhiều lần sửa khác nhau chưa được chọn sẽ giữ các dòng liên quan ở trạng thái chờ.

Mỗi dòng công việc, chứng từ hoặc ghi nhận có `row_id`, `source`, `revision`. Nhập `null` cho phần chưa biết và `[]` cho danh sách rỗng. Số lượng là số hữu hạn không âm. Các đơn vị dùng mã `m`, `m2`, `m3`, `ea`, `kg`, `t`, `L`, `set`, `bar`, `point`. Khóa công tác, mã lô và mã phạm vi phải giữ nguyên từ sổ gốc. Chi tiết bảng đặt trong tệp nháp `result_id` cùng danh sách nguồn. Đọc dòng rà soát theo trang bằng `report_id`.

## `site_output_reconcile`

Dùng `site-output-v1` với `vn-foreman` hoặc `vn-site-engineer`. Ghi `construction_contact` và `qa_contact` để giao phần chờ. Khi có nhân lực, khai báo `shift_start` và `shift_end` đầy đủ, kể cả ca qua đêm. Nếu chưa có hai mốc giờ, dùng `null` và giữ phần tính giờ chờ.

| Bảng | Trường bổ sung ngoài `row_id`, `source`, `revision` |
|---|---|
| `task_map` | `task_id`, `wbs`, `TaskUID`, `area`, `unit`, `effective_on`. Khai báo đúng lần sửa kế hoạch. Dùng `TaskUID: null` khi chưa có mã MS Project. |
| `work` | `task_id`, `wbs`, `TaskUID`, `area`, `crew_id`, `scope_ids`, `unit`, `planned`, `reported`, `rework`, `includes_rework`, `recipient`. Ghi phần kế hoạch trong cùng phạm vi và đơn vị của dòng tổ báo. |
| `inspections` | `work_row_id`, `qa_row_id`, `record_id`, `task_id`, `area`, `unit`, `scope_ids`, `documented`, `accepted`, `conclusion`, `checked_on`. `conclusion` nhận `accepted`, `partial`, `rejected`, `recorded`. Ghi `accepted` theo số đã xác nhận trên biên bản. |
| `labor` | `person_id`, `crew_id`, `area`, `start`, `end`. Giữ mã nhân sự và giờ vào ra theo bảng chấm công. Một thợ đổi tổ ghi hai khoảng giờ rời nhau. |
| `blockers` | `task_id`, `area`, `location`, `issue`, `recipient`, `due`, `status` (`open` hoặc `cleared`). |

`scope_ids` là mã phần việc đã chia để đối chiếu, ví dụ đoạn tường, mặt tường hoặc vùng đo. Hai tổ ghi chung phần việc hoặc chưa phân định được phạm vi thì giữ cả hai dòng chờ. Một dòng biên bản cần khớp phạm vi con của dòng công việc. Khi cùng mã biên bản và dòng QA xuất hiện lặp đúng nội dung, chỉ tính một lần. Hai biên bản cùng phủ một phạm vi con cần được QA/QC xác minh trước khi cộng.

Khi `includes_rework` là `true`, lấy lượng mới bằng `reported − rework`. Khi là `false`, `reported` đã là phần mới. Đội trưởng thử 32 m² gồm 4 m² sửa lại, giao 28 m² mới. Mẫu kỹ sư khu B có kế hoạch 80 m², tổ báo 65 m² mới và 50 m² có biên bản, trong đó biên bản xác nhận 45 m² nghiệm thu. Kết quả giao 15 m² chưa làm cho chỉ huy trưởng và 15 m² chờ đối chiếu cho QA/QC. Khi thiếu kế hoạch, phần chờ đối chiếu vẫn là 15 m². Giữ trống phần còn lại theo kế hoạch và chuyển vướng mắc mặt bằng trục B4 cho chỉ huy trưởng. Các tổng khác đơn vị có sổ riêng trong `data.by_unit`.

## `site_transfer_reconcile`

Ở mốc 0.19 dùng `site-transfer-tools-v1` với `vn-foreman`, kèm `warehouse_contact`. Mỗi dụng cụ có mã riêng trong `tools` cùng `item_code`, `lot_id`, `area`, `crew_id`. Với dụng cụ không theo lô, dùng `lot_id: null`.

Trong `movements`, ghi `tool_id`, `item_code`, `lot_id`, `area`, `ticket_id`, `transfer_id`, `line_id`, `event`, `from_location`, `to_location`, `receiver`, `quantity`, `unit` và `occurred_at`. Mỗi dòng dụng cụ rời có `quantity: 1`, `unit: "ea"`. Sử dụng các sự kiện sau.

| Sự kiện | Căn cứ ghép |
|---|---|
| `received` | Phiếu kho giao cho tổ, có người nhận. `transfer_id` là `null`. |
| `returned` | Phiếu tổ trả về đúng kho nguồn, có người nhận. `transfer_id` là `null`. |
| `transferred` | Phiếu xuất chuyển từ tổ hiện tại, ghi mã giao dịch và mã dòng. |
| `transfer_received` | Phiếu bên kia đã nhận, giữ mã giao dịch, mã dòng, mã dụng cụ, nơi giao nhận, số lượng và đơn vị. Ghi `ticket_id` riêng của phiếu nhận. |

Sau khi ghép hai đầu, chỉ tính một lượt chuyển cho dụng cụ. Phiếu lặp đúng nội dung không tăng số lượng. Nếu vừa có phiếu trả vừa có phiếu chuyển, thiếu người nhận hoặc lệch chứng từ, chuyển kho kiểm. Mẫu nhận 6 máy, trả 4, chuyển 1. Mã máy còn lại có trạng thái chưa có phiếu cuối ca. `unreconciled` gồm dụng cụ nhận đã xác minh chưa ghép được với phiếu trả hoặc cặp chuyển hợp lệ.

## `site_evidence_review` cho QA/QC

Dùng `site-evidence-qa-v1`, vai trò `vn-site-qa-qc` và `qa_contact`. Tạo một dòng `cases` cho mỗi vòng `round` của `inspection_id`. Giữ `case_revision`, `area`, `itp_item`, `itp_revision`, `drawing_id`, `drawing_revision`, `material_lot`, `ncr_id`, `ncr_status`, `hold_status`, `due`, `qa_reviewer`, `supervisor` và `official_result`. Các giá trị gốc của `official_result` là `accepted`, `rejected`, `not_recorded`. `ncr_status` nhận `none`, `open`, `closed`, `unknown`. `hold_status` nhận `not_required`, `open`, `released`, `unknown`.

Mỗi dòng `evidence` có `inspection_id`, `round`, `case_revision`, `area`, `itp_item`, `document_id`, `locator`, `kind`, `reviewer`, `reviewed_at`, `result`, `ncr_id`, `material_lot` và `measurement`. Loại `kind` gồm `drawing`, `itp`, `material`, `record`, `photo`, `measurement`, `hold_release`, `ncr_closure`, `qa_confirm`, `supervisor_confirm`. Giữ `measurement` theo số đo và đơn vị gốc `{ "value": 29.8, "unit": "MPa" }` hoặc `null`. `result` nhận `accepted`, `rejected`, `pass`, `fail`, `recorded`. Ngày giờ và người xác nhận cần có ở các dòng xác nhận. Dùng cùng mã vòng và lần sửa của ca kiểm được ghi nhận.

Kiểm riêng mỗi người xác nhận, mã lô và trạng thái điểm dừng. Xác nhận xử lý báo cáo không phù hợp (NCR) cần đúng mã NCR và vòng. Mẫu T01 dẫn BB-11, T02 chờ phiếu vật tư, T03 có ảnh và NCR-08 còn mở. Báo cáo giữ căn cứ của vòng cũ để truy lại, dùng bằng chứng vòng mới cho kết quả đang chờ.

## `site_evidence_review` cho HSE

Dùng `site-evidence-hse-v1`, vai trò `vn-hse-engineer`. Ghi `hse_contact`, `emergency_contact` và `emergency_active`. Nếu đang có sự cố hoặc nguy hiểm diễn ra, đặt `emergency_active: true`. Kết quả dừng tổng hợp thông thường và hiện người nhận khẩn cấp theo đầu mối dự án đã cấp. Công cụ không gửi thông báo.

Mỗi `cases` có `observation_id`, `round`, `case_revision`, `area`, `crew_id`, `owner`, `reviewer`, `due`, `status`. Trạng thái nguồn nhận `open`, `corrected`, `closed`. Với mỗi `evidence`, ghi `observation_id`, `round`, `case_revision`, `area`, `document_id`, `locator`, `kind`, `reviewer`, `reviewed_at`, `result`. Các loại gồm `before_photo`, `after_photo`, `reinspection`, `closure`. Xác nhận đóng cần người được giao kiểm, đúng vòng và có thời điểm đóng sau hoặc bằng lúc kiểm lại. Mẫu H01 đủ hai xác nhận. H02 có ảnh và chờ kiểm lại. H03 thiếu người nhận, chuyển phụ trách HSE phân công.

## Chạy lại mẫu

Gói nguồn của ba lệnh và ca theo bốn vai trò nằm trong mô-đun mẫu. [Dữ liệu mẫu](../examples/workbench/shifts.py)

```powershell
$env:PYTHONUTF8 = '1'
& .\.venv\Scripts\python.exe -B -m unittest -v tests.test_shift_reviews
```

Các bài kiểm chạy ngoại tuyến trên bản trích giả định và gồm ca trùng phạm vi, trùng biên bản, sai lần sửa, thiếu người nhận, giao ca qua nửa đêm và dừng khi có báo cáo khẩn cấp. Cần đối chiếu chứng từ và quyền xử lý tại công trình trước khi dùng một dòng nháp để quyết định nghiệp vụ.
