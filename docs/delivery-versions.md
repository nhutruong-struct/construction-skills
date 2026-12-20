# R31 · Kiểm bản giao theo đúng nội dung tệp

[Mẫu](../examples/workbench/delivery_versions.py) · [Bộ kiểm](../servers/delivery_versions.py) · [Bài hồi quy](../tests/test_delivery_versions.py)

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m unittest tests.test_delivery_versions
& $py -B -m examples.workbench.assignments --role R31
```

Lệnh `cde_check_delivery` nhận `source_id` của hồ sơ `review-r31-v1`. Dùng bản sao đã được phép đọc, không đồng bộ CDE. Cùng tên và lần sửa R2 vẫn có thể có hai phiên bản lưu V02 và V03. Kiểm riêng từng phiên bản, giữ dấu và số biên bản cũ.

## Hồ sơ

Mỗi bảng có mã dòng `id` dạng chữ. Khóa phiên bản gồm `package, milestone, file_id, name, revision, version`. Các ngày dùng YYYY-MM-DD. Bản kê kiểm quyền, dự án, phạm vi, lần sửa và dấu nội dung từng bảng.

| Bảng | Căn cứ |
|---|---|
| `packages` | Kế hoạch tổng. Mã dòng trùng mã gói. Khai khóa phiên bản, `ref, owner, reviewer, approver, due` và `previous_version` khi có bản thay |
| `team_plans` | Kế hoạch nhóm riêng, có `ref` độc lập, cùng khóa, cùng ba vai trò và `confirmed=true` |
| `files` | Bản sao theo khóa, `authorized=true`, `content_base64` chuẩn và `sha256` gồm 64 ký tự hex thường. Giới hạn 2 MiB mỗi bản sau giải mã, trong giới hạn chung của gói. Tên tệp IFC không kèm đường dẫn |
| `receipts` | Biên nhận riêng từng phiên bản gồm khóa, dấu SHA-256, ngày `date`, `receiver`, `confirmed`. Giữ mã `id` cho bước kiểm |
| `reviews` | Biên bản kiểm gồm khóa, dấu SHA-256, `receipt_id, date, reviewer, outcome`. Bản thay cần `replaces` dẫn đúng mã biên bản cũ và `authority` xác nhận quan hệ thay |
| `dependencies` | Mỗi lượt chuyển tiếp có `ref, milestone, confirmed` và hai đầu `source, target`. Mỗi đầu ghi `package, version, file_id, review_id, sha256`. Truy theo cả năm trường, tách quan hệ thiếu căn cứ hoặc đích không duy nhất |
| `sheet_links` | Bảng nối tờ độc lập gồm khóa, dấu SHA-256, `receipt_id, ref, sheet, sheet_revision, confirmed`. Đây là liên kết tờ với gói BIM. Hồ sơ giấy phép phải có biên nhận riêng |

Bộ kiểm tính lại SHA-256 trên byte tệp đã giải mã rồi so với bản khai, biên nhận và biên bản kiểm. Không dùng ETag thay thế. Khi thiếu tệp hoặc chưa được phép đọc, `verification=metadata_only`, gói chưa đủ căn cứ. Dấu không khớp hoặc nhận sau ngày kiểm cũng giữ chờ. Xem `data.files`, `links` và `evidence_rows` để lần lại. `summary.pending` đếm gói chờ, `violations` đếm dòng vướng, gồm cả quan hệ chuyển hoặc liên kết tờ chưa khớp. `unassigned` đếm gói thiếu kế hoạch nhóm hoặc người phụ trách phù hợp.

## Ba trạng thái

- Mẫu đầu có P01.ifc R2 bản V02. Bên nhận ghi RC-P01-V02 và bên kiểm ghi QC-P01-V02. P02 độc lập đủ hồ sơ, P03 chờ kế hoạch nhóm.
- `changed_file(reviewed=False)` thay byte và phiên bản P01 bằng V03, giữ nguyên tên và R2, nhận theo RC-P01-V03. Biên bản V02 không bao phủ V03. Xem `previous_sha256` và `received_sha256`. Chỉ P02 đủ căn cứ.
- `changed_file()` thêm QC-P01-V03 dẫn đúng V03 và biên bản trước. `data.reopen` liệt kê P04 và P05 đã dùng bản trước qua hai lượt chuyển. P06 theo P02 giữ nguyên. Trong `data.sheet_links`, KT-01 R04 dẫn đúng P01 V03. Tệp, người nhận, ngày kiểm và hồ sơ nối tờ còn phải được quản lý BIM, kiểm soát tài liệu và PM xác nhận.

Bản thử `mode=sample` dùng trích STEP IFC4 rất nhỏ, chứa quan hệ tầng, phòng và thiết bị. Bộ đọc giới hạn ở đúng cấu trúc mẫu. `data.asset_changes` ghi EQ-01 tầng L1 từ P101 sang P201. EQ-02 tầng L2 vẫn ở P102. Với `mode=project`, kết quả chỉ đối chiếu tệp và chứng từ đã cấp. Mỗi dòng kiểm phiên bản nêu rõ phần chưa kiểm vị trí (`asset_location_check=not_checked`). Hai trường `summary.moved_assets` và `data.asset_changes` trả về `null`. Không diễn giải ô trống thành không có thiết bị đổi phòng. Khi bàn giao cho R33, cần danh mục vị trí độc lập đã xác minh. Chưa kiểm ngữ nghĩa IFC tổng quát, chữ ký, trạng thái máy chủ hoặc tính xác thực của nội dung gốc trên CDE. Không tự chuyển hồ sơ hay phát hành tệp.
