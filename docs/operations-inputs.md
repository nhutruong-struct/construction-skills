# Hồ sơ bổ sung và phiếu bảo trì

Hai lệnh nhận `source_id` trỏ đến một gói JSON trong kho dự án. Xem [mẫu giả định](../examples/workbench/operations.py) và [bài kiểm liên thông](../tests/test_operations_review.py). Chạy từ thư mục gốc trong PowerShell.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_operations_review -v
& $py -B -X utf8 -c "import json; from examples.workbench.operations import permit_case; print(json.dumps(permit_case(), ensure_ascii=False, indent=2))"
```

Mỗi gói và dòng nguồn ghi `project`, `ref` (mã văn bản), `revision` (lần sửa), `date` dạng YYYY-MM-DD và `locator` (tờ, trang hoặc ô). Gói có `as_of` theo ISO 8601 kèm múi giờ. Để trống phần chưa biết. Hai dòng cùng khóa và nội dung chỉ tính một lần. Nếu nội dung khác nhau, giữ chờ để kiểm trước khi dùng. Mọi kết quả chỉ là bản nháp, không tự duyệt, nộp, đóng phiếu hoặc vận hành thiết bị.

Với chỉ tiêu và số giờ chạy (`orders.due_hours`, `readings.hours`, `evidence.done_hours`), dùng [chuỗi thập phân có dấu chấm, không ngăn nghìn](commercial-inputs.md). `"0.500"` và `"1234.560"` hợp lệ. `"1.234"` và `"300.125"` được đọc là số thập phân mà không cảnh báo về dấu phân cách. Lệnh dừng để kiểm cách ghi số cả bảng nếu phần nguyên từ 1 đến 999 và phần lẻ có đúng ba chữ số, tận cùng bằng 0. Với `"300.000"`, kiểm lại nguồn rồi nhập `300000` hoặc `300`.

## 32 · Kiểm bảng hồ sơ theo yêu cầu đã xác minh

`permit_dossier_review` đọc gói `profile` bằng `permit-v1`. Người phụ trách cung cấp căn cứ đã xác minh theo địa bàn và thời điểm. Phép kiểm chỉ so nội dung bản trích, không tra cứu pháp luật, xác định hiệu lực thực tế hay kết luận đủ điều kiện cấp phép.

Gói và các nguồn hồ sơ dùng chung `procedure_id` và `locality`. Từ bảng danh mục trở xuống, thêm `block` (khối) và `indicator` (mã chỉ tiêu).

| Nguồn | Nội dung |
|---|---|
| `procedure` | `source`, `verified`, `verified_by`, `checked_on`, `valid_from`, `valid_until`, `requires_authorization` |
| `authorization` | Nếu nguồn yêu cầu ủy quyền, ghi `representative`, `procedure_revision`, `confirmed`, `valid_from`, `valid_until` |
| `requirements` | Mỗi dòng có `procedure_revision`, `unit`, `method`, `owner`, `supplement_required` cùng các cặp mã và lần sửa dự kiến cho ba nguồn, ví dụ `drawing_ref` và `drawing_revision` |
| `application`, `indicator_table`, `drawing` | Đơn, bảng chỉ tiêu, bản vẽ ghi `value`, `unit`, `method`. Chỉ so khi đúng mã, phiên bản, phạm vi, đơn vị và cách đo |
| `requests` | Yêu cầu bổ sung ghi `issue_id`, `issue_revision`, `discipline`, `transmittal`, `sheet`, `receipt_id`, `milestone`, `owner`, `change` và hạn `due` theo nguồn |
| `receipts` | Cùng sáu trường đầu của yêu cầu và `confirmed`. Biên nhận nộp lại cần `resubmission` bằng true cùng ngày hoặc sau phản hồi |
| `rfi_id` | Mã sổ RFI trong kho, cùng dự án và không sau ngày chốt. Công cụ đối chiếu lại sổ bằng `rfi_revision_review` |

Mẫu `permit_case()` dùng đơn DON-01 ghi 4.820 m², bảng CT-01 ghi 4.820 m² và tờ KT-01 R03 ghi 4.880 m². `delta` bằng bản vẽ trừ đơn, tức +60 m². `table_delta` bằng bảng chỉ tiêu trừ đơn, tức 0. Phản hồi RFI-17 của R02 không giải quyết R03. Thiết kế kiểm phép cộng, pháp chế rà nguồn và biên nhận. Khi thiếu căn cứ, giữ cả nguồn đọc được và để trống chênh lệch chưa thể tính.

`data.open_items` liệt kê việc còn chờ. `data.rfi_inputs` là dòng nháp theo cấu trúc `issues` của sổ RFI. Trước khi dùng, đối chiếu đúng phiếu chuyển, bộ môn và lần phát hành. Trong bài kiểm, đổi diện tích tờ KT-01 thành 4.900 m² rồi đưa dòng R03 đã đối chiếu vào sổ của [mẫu báo cáo PM](../examples/workbench/management.py) cho mức chênh +80 m². Giữ lại R02 trong sổ.

## 33 · Kiểm phiếu bảo trì theo kỳ

`fm_workorder_review` đọc `profile` bằng `workorders-v1`. Ghi `period_start`, `period_end` và đặt ngày chốt trong kỳ. Ghép tài sản, phiếu, minh chứng theo `asset_id`, `serial`, `space_name` và `system_name`.

| Nguồn | Nội dung |
|---|---|
| `assets` | Từng tài sản ghi `verified`, `installed_on`, `warranty_until`, `manual`, `manual_revision`. Có thể thay cả bảng bằng `fm_package_id` trỏ gói CS-FM-1 của `bim_handover` cùng dự án, có dấu kiểm nguyên vẹn |
| `requirements` | Một yêu cầu mỗi tài sản, gồm `asset_id`, `requirement_id`, `target_revision`, `procedure`, `procedure_revision`, `approved` và danh sách `required_fields` |
| `orders` | `work_id`, `asset_revision`, `requirement_id`, mã và lần sửa quy trình, `owner`, `status` bằng `open` hoặc `completed`. Dùng `unit` bằng `day` với `due_on` hoặc `h` với `due_hours`. Có thể thêm `fault_code` để gom lỗi tái diễn |
| `evidence` | `work_id`, `work_revision`, `unit`, `confirmed`, `checked_by`, `done_on` và `done_hours` nếu theo giờ chạy |
| `readings` | Chỉ số tại ngày chốt theo `asset_id`, `serial`, `unit` bằng `h`, `hours`. Dùng danh sách rỗng khi không có phiếu theo giờ |

Tỷ lệ đúng hạn bằng số phiếu có minh chứng hoàn tất chậm nhất vào ngày hẹn chia số phiếu đến hạn từ đầu kỳ tới ngày chốt, nhân 100 và làm tròn hai chữ số thập phân. Không tính phiếu theo giờ chạy vào mẫu số. Không có phiếu đến hạn hoặc chưa đủ căn cứ xác định tỷ lệ thì để trống. Phiếu mở đúng ngày hẹn và phiếu mở quá hạn được tách riêng.

Trong `fm_case()`, 9/12 phiếu đúng hạn đạt 75%, một phiếu hoàn tất trễ, WO-11 và WO-12 quá hạn còn mở. Trưởng kỹ thuật nhận `data.shift_handover`. Phiếu sai tài sản hoặc thiếu bằng chứng giữ trạng thái `hold` trong `data.register`.

`fm_case(linked=True)` thêm `bim_requirements` gồm ba mã nguồn của `bim_requirements_trace`. Từng yêu cầu ghi thêm `scope`, `milestone`, `requirements_revision` và `criterion`. Kiểm cả tiêu chí, mốc và bằng chứng của từng mã. Đổi EIR-04 từ R02 sang R03 trong mẫu chỉ đưa AS-001 và WO-01 vào `data.affected_assets`. Quản lý BIM và trưởng kỹ thuật đối chiếu lại dữ liệu trước khi dùng phiếu.
