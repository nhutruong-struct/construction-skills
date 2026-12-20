# Từ thay đổi thiết bị đến tờ và bản in thử

Các bộ kiểm R29, R30 và R36 dùng cùng hợp đồng gói thử. `print_coordination.review(code, header, tables)` nhận hồ sơ đã đăng ký theo dự án và phạm vi. Mỗi dòng có `id` riêng trong bảng, khác với mã tờ, mã chủ đề hay mã việc. Các kết quả nối lại bản trích bằng `links` và chỉ nơi cần người phụ trách kiểm. Tất cả ca dưới đây dùng thiết bị, mô hình và bản vẽ giả định.

## R29 · Phần tử, khung nhìn, tờ và PDF

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `changes` | `equipment_id, level, model_id, before_revision, after_revision, old_guid, new_guid, old_mm, new_mm, unit, approved, record` |
| `objects` | `phase, equipment_id, level, model_id, model_revision, guid, size_mm, unit` |
| `relations` | `equipment_id, level, model_id, model_revision, guid, sheet_id, view_id, kind` |
| `sheets` | `phase, sheet_id, sheet_number, sheet_revision, level, views` |
| `renames` | `sheet_id, before_number, after_number, before_revision, after_revision, confirmed, record` |
| `exports` | `sheet_id, sheet_number, sheet_revision, filename, page, pdf_sha256, transmittal` |

`phase` nhận `before` hoặc `after`. Giữ mã ổn định của thiết bị và khung nhìn. Dùng `kind: "view"` hoặc `"schedule"`, và mã khung nhìn trong `views`. Mã hiển thị của tờ có thể đổi, giữ `sheet_id` ổn định. Tên PDF trong bài kiểm dùng mẫu `<sheet_number>-<sheet_revision>.pdf`. Mỗi tờ có một dòng PDF và trang đã kiểm trong danh mục chuyển.

EQ-01 tại L1 đổi quy cách từ 250 lên 300 mm ở bản R03. Hai tờ S-01 và S-02 đổi số. Nếu PDF còn số S-01A và S-02 mất V-02, giữ đúng hai tờ. Tám tờ còn lại, gồm tờ dẫn EQ-02 ở L2, giữ kết quả độc lập. Kiểm này dùng bản trích danh mục PDF, còn R36 kiểm bytes và phiếu đo bản in. Trưởng nhóm dựng hình và điều phối tài liệu nhận danh sách tờ cần xử lý.

## R30 · Giữ chủ đề BCF khi đổi GUID

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `previous`, `current` | `topic_id, test_id, run, model_a, revision_a, guid_a, model_b, revision_b, guid_b, zone, selection, equipment_id, xyz, unit, receipt_id` |
| Bổ sung cho `previous` | `tolerance_mm, tolerance_record` |
| `aliases` | `model_id, before_revision, after_revision, old_guid, new_guids, zone, equipment_id, relation, confirmed, record` |
| `receipts` | `scope, result_id, sha256, result` |

Giữ cặp mô hình, lớp vị trí, mã lượt kiểm, lựa chọn và tọa độ XYZ theo mm. Nối hai đầu chỉ theo GUID gốc hoặc bảng đổi mã đã xác nhận của đúng mô hình, tầng, thiết bị và hai lần sửa. `relation: "one_to_one"` dùng một GUID đích. `"split"` đánh dấu một GUID tách thành nhiều GUID, giữ việc chờ. Đảo thứ tự hai đầu của một bản kết quả giống nhau chỉ tính một lượt. Một kết quả quá dung sai vị trí hoặc trùng ánh xạ giữ riêng vấn đề liên quan.

`receipt_id` trỏ đến mã dòng trong bảng `receipts`. Gói lưu kết quả `bim_federation_preflight` đầy đủ, với SHA-256 tính trên JSON chuẩn bằng `servers.storage.encode(result)`. `result_id` dẫn hồ sơ gốc đã đọc lại. Worker đối chiếu dấu của bản trích, dòng vấn đề lần cũ, cặp lần mới và phiên bản mô hình qua các điểm đối chứng. Bên chuẩn bị gói chịu trách nhiệm lấy bản trích từ đúng hồ sơ gốc.

Tám chủ đề gồm năm giữ GUID, hai có ánh xạ một đối một và một bị tách. Bài kiểm nối được bảy và giữ chủ đề BCF-08 chờ điều phối. Thiếu lượt mới thì chủ đề cũ vẫn mở. Điều phối BIM cùng hai chủ trì bộ môn kiểm bảng chuyển.

## R36 · Đo đoạn đối chứng trên bản in thử

| Bảng | Trường bổ sung ngoài `id` |
|---|---|
| `sheets` | `sheet_id, sheet_number, sheet_revision, package_revision, level, equipment_id, paper_width_mm, paper_height_mm, requires, receipt_id` |
| `views` | `sheet_id, sheet_revision, view_id, page, reference_id, scale, model_length_mm, unit, tolerance_mm` |
| `pdfs` | `sheet_id, sheet_revision, filename, page, width_mm, height_mm, sha256, content_b64` |
| `measurements` | `sheet_id, sheet_revision, view_id, page, reference_id, pdf_id, pdf_sha256, measured_mm, unit, method, checked_by, record` |
| `receipts` | `scope, result_id, sha256, result` |

`result` trong biên nhận là JSON đã đọc lại của `shopdrawing_package_review`. Giữ dấu JSON chuẩn, phạm vi, lần sửa gói và đúng dòng trạng thái tờ. `requires` ghi mã những tờ bắt buộc phải đủ căn cứ trước khi chuyển tờ hiện tại.

Gói PDF chứa bytes được cấp đọc dưới dạng Base64, tối đa 1 MiB văn bản Base64 cho mỗi tệp trong bộ kiểm. `sha256` tính trên bytes PDF, tách khỏi dấu JSON của biên nhận nghiệp vụ. Kiểm mã tờ, lần sửa, trang từ 1 trở đi, khổ trang và dấu PDF. Lấy số đo từ bản vector hoặc phiếu đo độc lập, khai `method: "vector"` và tên người kiểm. Worker xác minh bytes, phép tính và liên kết phiếu đo. Nó dùng số đo đã cấp, và việc đo vector trên PDF mẫu được thực hiện ở bước chuẩn bị hồ sơ. Bản scan hoặc bản in giấy cần phép đo và hồ sơ riêng.

`scale` là mẫu số của tỷ lệ 1:n. Dùng `null` cùng `reference_id`, `model_length_mm`, `tolerance_mm` rỗng khi khung ghi không theo tỷ lệ. Các khung trên cùng tờ có tỷ lệ và chỉ số đối chứng riêng. Số đo và dung sai đều dùng mm.

Tờ S-01 R03, khung V-01, đoạn CHK-01 dài 3.000 mm. Tỷ lệ 1:50 cho chiều dài 60 mm trên trang A3 420×297 mm. PDF mẫu đo 57 mm lệch −3 mm, vượt ±0,5 mm. Giữ S-01 và S-02 phụ thuộc. S-03 vẫn đủ căn cứ. Bản sửa đo 60 mm, hai tờ trở lại trạng thái có thể trình kiểm.

## Chạy kiểm ngoại tuyến

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_print_coordination -v
```

[Các bộ hồ sơ mẫu](../examples/workbench/print_coordination.py) gồm ảnh chốt chuẩn, nguồn có sai lệch và lần sửa có căn cứ. Tệp PDF chỉ minh họa phép đo bản thử. Việc phát hành, ký duyệt hoặc nghiệm thu thuộc người được giao.
