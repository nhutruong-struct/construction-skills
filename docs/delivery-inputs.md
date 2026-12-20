# Kiểm gói giao nộp BIM theo kế hoạch

`cde_check_delivery` có hai cách dùng. Với ba mã `manifest_id`, `bep_id`, `matrix_id`, giữ phép [kiểm bảng kê](tables.md) và đầu ra cũ gồm `report_id`, `violations`, `unassigned`. Khi cần kiểm cả gói chưa được giao, bổ sung đồng thời `expected_id` và `review_evidence_id`. Bản nháp năm nguồn liệt kê từng gói, các hồ sơ còn thiếu và người cần xử lý. Không phát hành hay đổi trạng thái trên CDE.

Xem [nguồn mẫu](../examples/workbench/delivery.py) và [bài kiểm](../tests/test_delivery_readiness.py). Từ thư mục gốc trong PowerShell, chạy kiểm và xem trọn yêu cầu cho ca năm gói.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_delivery_readiness -v
& $py -B -X utf8 -c "from examples.workbench.delivery import ifc_case; import json; print(json.dumps(ifc_case(), ensure_ascii=False, indent=2))"
```

## Chuẩn bị năm nguồn

Mỗi mã trỏ đến một tài liệu riêng trong kho. Tên tệp và ngày trong ví dụ là giả định. Các ngày dùng dạng YYYY-MM-DD. Giữ phiên bản ở dạng văn bản, đối chiếu đúng cả số 0 ở đầu.

| Mã | Dữ liệu |
|---|---|
| `manifest_id` | Danh mục thực nhận gồm `filename`, `revision`, `state`, `suitability`, `discipline`, `loin` (mức nhu cầu thông tin), `owner` |
| `bep_id` | Quy tắc từ kế hoạch thực hiện BIM. Giữ `prefix`, `revisions`, `states` như [mẫu BEP](../examples/tables/bep.json) |
| `matrix_id` | Ma trận trách nhiệm theo `discipline`, `loin`, `owner`. Thiếu hoặc trùng phân công thì chuyển trưởng bộ môn và PM kiểm |
| `expected_id` | Kế hoạch tổng và kế hoạch nhóm trong một JSON. Ghi `scope`, `milestone`, `as_of`, `revision`, `source`, `packages` và `team_plan` |
| `review_evidence_id` | JSON ghi cùng `scope`, `milestone`, `as_of`. Khóa `plan_revision` khớp lần sửa kế hoạch, `expected_id` và `manifest_id` khớp hai mã nguồn đầu vào. Ghi hai danh sách `received` và `checks` |

Trong nhánh năm nguồn, danh mục thực nhận và ma trận có thể dùng CSV UTF-8, XLSX một trang tính hiện, hoặc JSON có khóa `rows` chứa các dòng chữ đúng các cột trên. Bảng chưa có dòng dùng `{"rows":[]}`. Giới hạn 1.000 dòng mỗi bảng. Quy tắc BEP được áp dụng lại trên danh mục thực nhận.

### Khớp từng gói

Bốn danh sách dưới đây ghép theo `package_id` tại cùng mốc. Mỗi dòng ghi `filename`, `revision`, `format` và `unit` theo nguồn, ví dụ IFC4 và mm. Công cụ so thông tin người cung cấp đã trích. Kiểm nội dung hoặc cấu trúc bên trong IFC cần công cụ đọc mô hình riêng.

- `packages` ghi yêu cầu của kế hoạch tổng, gồm thêm `discipline`, `loin`, hạn `due`, người lập `owner`, người kiểm `reviewer`, người duyệt `approver`.
- `team_plan` có cùng các thông tin trên và căn cứ `source`, cờ `confirmed` cho biết phạm vi nhóm đã được xác nhận. Khi đổi phụ lục, kiểm lại các đầu mối và lịch.
- `received` ghi ngày nhận `received_on`. Tên và lần sửa phải khớp danh mục thực nhận.
- `checks` ghi `record_id` (mã biên bản), `locator` (tờ hoặc dòng), `reviewer`, `checked_on` và `outcome`. Cần bằng chứng kiểm đạt `pass`, đúng người, đúng bản, từ ngày nhận đến ngày chốt. Nhiều dòng độc lập có thể dùng chung biên bản khi mỗi dòng có vị trí riêng.

Gói nhận đúng ngày hẹn vẫn trong hạn. Tệp nhận trễ hoặc quá hạn chưa nhận cần rà lịch. Tệp thừa, tên trùng, sai đơn vị, biên bản cũ và đầu mối thiếu đều giữ lại để đối chiếu. Các gói độc lập vẫn được kiểm.

## Đọc kết quả và chuyển bước

Trong nhánh năm nguồn, `ready` đếm gói đủ căn cứ để quản lý BIM rà, `pending` đếm gói kế hoạch còn chờ, `extra` đếm mục thừa chưa ghép, `late` đếm mục quá hạn. `violations` đếm dòng cần xử lý trong toàn bộ bảng, `unassigned` đếm gói thiếu hoặc sai đầu mối. Hai số này có thể trùng phạm vi. `bep_violations` và `bep_unassigned` tách riêng kết quả kiểm BEP của danh mục thực nhận.

- `delivery_case()` có ba gói trong kế hoạch tổng và hai trong kế hoạch nhóm. P03 của cơ điện thiếu kế hoạch nhóm, người duyệt và hồ sơ nhận. Bảng vẫn có đủ ba dòng.
- `ifc_case()` có năm gói yêu cầu IFC4 bản R2. P01–P03 đủ căn cứ. P04 nhận RVT, P05 có tệp R2 nhưng biên bản R1.
- `delivery_case(linked=True)` dùng bộ nguồn của `bim_requirements_trace` qua `bim_requirements` trong kế hoạch. Gói liên quan có `asset_id`, `requirement_id`, `requirements_revision`, `target_revision` và `criterion`. Biên bản ghi cùng mã tài sản, yêu cầu và phiên bản đích. Đổi EIR-04 sang R03 sẽ giữ P03 của AS-001. Đối chiếu `data.asset_requirements` với `data.affected_assets` của [ca bảo trì liên thông](operations-inputs.md). Phiếu WO-01 cần kiểm lại nguồn trước khi dùng.

Khi đủ căn cứ vẫn cần người có thẩm quyền quyết định chuyển mốc. Trường `released` luôn bằng false. Dùng [đối soát CDE](cde-snapshot.md) riêng khi kiểm tra biên nhận.
