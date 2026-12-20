# Bản xem cục bộ cho liên kết, bộ tờ và gói CDE

Ba lệnh dùng [hợp đồng hiện có](../schemas/tools.json) trong chế độ `plan_and_approve` khi Hub đã đăng ký từng lệnh. Mã `proposal_id` trỏ tới hồ sơ riêng loại `advisory` trong kho cục bộ. Không thể chuyển mã này sang lập kế hoạch, duyệt hay thực thi. Dùng `report_id` với `read_report` để đọc kết quả và SHA-256 của từng nguồn. Không có kết nối Revit, xuất tệp ra đích hay truyền dữ liệu ra CDE.

[Bộ mẫu](../examples/workbench/advisory.py) dùng dự án giả định `demo`. Trong mỗi ca, đối số `args` trỏ đến các mã tài liệu dưới `assets`. Chạy [kiểm thử](../tests/test_advisory.py) hoặc in một gói mẫu từ PowerShell tại thư mục gốc.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_advisory -v
& $py -B -X utf8 -c "from examples.workbench.advisory import batch_case; import json; print(json.dumps(batch_case(), ensure_ascii=False, indent=2))"
```

Các ví dụ dùng ảnh chụp dữ liệu đã đăng ký. Phiên bản, thẩm quyền và thời hạn chỉ được đối chiếu theo hồ sơ cung cấp. Muốn xác minh trạng thái hiện thời cần người có thẩm quyền kiểm lại nguồn gốc. Các mã là định danh nội bộ. Không nhập URL, thông tin xác thực hoặc đường dẫn.

## Liên kết mô hình

`revit_propose_links` nhận `document_id`, `revision`, `links_id` và `control_points_id`. Ba tài liệu JSON cùng ghi `project_id`, `document_id` và `revision` của đích. Dùng `links_case()` để xem cấu trúc.

| Nguồn | Trường cần đối chiếu |
|---|---|
| Tài liệu đích | `complete`, `crs`, `datum`, `axes` bằng `XYZ`, danh sách `links` có `link_id`, `revision` hiện tại, danh sách mốc đối chứng `points` |
| Yêu cầu | Mỗi dòng `links` có `link_id`, `current_revision`, `reload_revision`, cùng hệ tọa độ, cao độ và trục với đích. Ghi `source`, `confirmed`, danh sách mã mốc dùng để xác lập phép chuyển `fit_points`, góc `rotation_deg`, độ dời `dx_mm`, `dy_mm`, `dz_mm` |
| Điểm kiểm | `complete`, `source`, `confirmed`, `limit_mm`. Mỗi dòng `links` ghi mã liên kết, `revision` dự kiến nạp, cùng hệ và trục với đích, danh sách `points` |

Mỗi điểm ghi `point_id`, `x`, `y`, `z`, `unit` bằng m hoặc mm và `independent` bằng true. Khai ít nhất hai mã mốc khác nhau đã dùng để xác lập phép chuyển trong `fit_points`. Tập điểm kiểm độc lập phải khớp tập mốc đã khai ở đích và nằm ngoài `fit_points`. Tập điểm ở mỗi phía cần có ít nhất hai vị trí XY khác nhau để kiểm được góc quay. Đổi tọa độ sang mm, quay trong mặt phẳng XY quanh gốc theo góc đã xác nhận, sau đó cộng độ dời XYZ. Lấy tọa độ đã chuyển trừ tọa độ đích. So chiều dài vectơ chênh ba chiều với cận, tính cả trường hợp bằng cận. Công cụ kiểm phép chuyển có sẵn trên các mốc đã khai.

Trong mẫu, M03 lệch (+3, +4, 0) mm. `max_error_mm` bằng 5. Thiếu mốc, trùng mã, khác phiên bản hoặc sai hệ, thiếu xác nhận hoặc vượt cận đều dừng trước khi lưu bản xem.

## Bộ tờ dự kiến xuất

`docs_propose_batch` nhận `document_id`, `revision`, `set_id`, `preflight_id`, `format` và `destination_id`. Bốn tài liệu ghi cùng `project_id` và ngày chốt `as_of` dạng YYYY-MM-DD. Xem `batch_case()`.

1. Ảnh chụp tài liệu ghi `revision` và danh sách `sheets`. Mỗi tờ có `sheet_id`, `sheet_no`, `title`, `revision`, `current` và `valid_until`. Hiệu lực tính cả ngày cuối.
2. Bộ tờ ghi mã tài liệu, lần sửa đích, định dạng và đích xuất như đối số. Mỗi tờ trong `sheets` ghi mã, số tờ, lần sửa tờ và `filename`. Đích xuất ghi danh sách định dạng `formats`, tên tệp hiện có `existing`, cờ kiểm kê đủ `complete` và căn cứ quyền xuất `can_export`.
3. Phiếu kiểm ghi cùng đích, lần sửa, định dạng, mã bộ tờ, `reviewed_by`, `manifest_id`, `checklist_id`, `counts` gồm `blockers`, `warnings`, `skipped` đều bằng 0. `fingerprints` chứa năm SHA-256 cho `document`, `set`, `destination`, `manifest`, `checklist`. Với JSON dùng UTF-8, sắp xếp khóa, không cách thừa, giữ ký tự Unicode. Với CSV hoặc XLSX dùng byte gốc.
4. Công cụ chạy lại `docs_preflight` trên bảng kê và bảng kiểm đã gắn dấu nguồn. Có thể dùng bảng kê JSON dạng `rows` chứa các cột chữ `sheet_no`, `title`, `revision`, `title_block`, `viewport_inside`, `missing_tags`. Không lập bản xem khi còn cảnh báo, thiếu bằng chứng, sai tờ hoặc nguồn thay đổi.

Định dạng gồm PDF, DWG hoặc PNG. Phần mở rộng trong tên dự kiến dùng dấu chấm và chữ ASCII, có thể viết hoa hoặc thường. Công cụ chuẩn hóa Unicode và bỏ phân biệt hoa thường khi kiểm va chạm, rồi giữ tên gốc trong bản xem. Chặn đường dẫn, tên thiết bị hệ thống, tên trùng giữa các tờ hoặc trùng tệp đã có. Mẫu có `files` bằng 2, chỉ phản ánh số tệp dự kiến.

## Gói CDE

`cde_propose_sync` dùng lại [đối soát bản trích CDE](cde-snapshot.md) của môi trường thử. `connector_id` trỏ tới bản chụp `capture` cục bộ. `remote_revision` là ETag cơ sở đã chọn. `action` là `share`, `publish`, `archive` hoặc `sync_bcf`. Ví dụ `cde_case(action="sync_bcf")` có một nháp chủ đề.

`payload_id` trỏ tới bảng mã `intent_id`, `document_id`, `manifest_id`, `bep_id`, `matrix_id`, `topic_id` và `release_id`. Chủ đề để null khi xem chuyển trạng thái. Bảng giao nộp và ma trận trách nhiệm dùng CSV đúng hợp đồng CDE hoặc JSON có `rows` với cùng các cột chữ. Tài liệu giao nộp dùng dấu băm trên byte gốc.

Tệp `release_id` ghi `source` là mã một hồ sơ xác nhận riêng đã đăng ký cùng kho. Cả hai tệp có `confirmed`, `endpoint_id`, `project_id`, `principal_id`, `snapshot_id`, `container_id`, `revision`, `base_etag`, `action`, `intent_sha256` và `capture_sha256`. Hồ sơ xác nhận có `record_ref` để người kiểm truy lại chứng từ. Mỗi dấu SHA-256 lấy từ JSON chuẩn hóa của gói yêu cầu hoặc bản chụp. Khi đổi nội dung, GUID chủ đề BCF, mục đích sử dụng hoặc bản chụp, cần xác nhận gói mới. Thiếu quyền đọc hoặc sai dự án thì từ chối. Khi thiếu quyền hành động ở dự án hoặc tài liệu, thiếu căn cứ thẩm quyền, ETag thay đổi, nội dung lệch hoặc lịch sử chưa rõ, kết quả trả số xung đột `conflicts` và lưu hồ sơ chặn với `draft` bằng null.

Khi không có xung đột, trạng thái là `review_only`. Các trường `sent`, `write_allowed`, `executable` luôn bằng false. Bản trích không chứng minh quyền thực tế trên dịch vụ.


## Mở bản xem được lưu ở máy

Sau khi [chuẩn bị kho mẫu](workbench.md), thử bằng PowerShell. Chỉ dùng thư mục kho thử đã tạo. Ba lệnh kiểm liên kết, bộ tờ và đồng bộ CDE thuộc chế độ lập và duyệt nhưng không phát sinh kế hoạch có thể thực hiện.

```powershell
$py = '.\.venv\Scripts\python.exe'
$localDemo = @('--root','.qa/roles-demo','--project','demo-roles','--mode','plan_and_approve')
$preview = & $py -B -m servers.local @localDemo call docs_propose_batch '@.qa/roles-demo/requests/sheet-preview.json' | ConvertFrom-Json
& $py -B -m servers.local @localDemo show-preview $preview.proposal_id
```

So bản chụp CDE và hồ sơ thẩm quyền, rồi xem lại trạng thái trong cùng dự án. Đối chiếu các trường `conflicts`, `draft` và `sent`. Gói có xung đột không được trình như một đề xuất đủ căn cứ.

```powershell
$cde = & $py -B -m servers.local @localDemo call cde_propose_sync '@.qa/roles-demo/requests/cde-preview.json' | ConvertFrom-Json
& $py -B -m servers.local @localDemo show-preview $cde.proposal_id
```

Để xem điều kiện liên kết trên mốc đã trích, chạy cùng chế độ cục bộ.

```powershell
$link = & $py -B -m servers.local @localDemo call revit_propose_links '@.qa/roles-demo/requests/link-preview.json' | ConvertFrom-Json
& $py -B -m servers.local @localDemo show-preview $link.proposal_id
```
 Mã dùng cho `show-preview` chỉ có giá trị trong cùng kho và cùng dự án. Lệnh đọc bản nháp chỉ in JSON trên máy. Không dùng mã này với `plan_actions`.
