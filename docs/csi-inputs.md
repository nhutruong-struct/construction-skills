# Đối chiếu bản trích CSI

Người lập mô hình và người kiểm độc lập dùng bản nháp để truy về từng dòng tính, tờ vẽ và dòng giao tải. Chỉ chuyển phần có xác nhận của kỹ sư sang Shopdrawing. Các lệnh đọc bảng đã trích, không mở tệp gốc của CSI, chạy phân tích hay kết luận khả năng chịu lực.

## Thử với dữ liệu giả định khu B

Xem [bộ nguồn và đối số mẫu](../examples/workbench/csi.py) và [bài kiểm](../tests/test_csi_review.py). Các mã phiên bản, thời điểm, quy ước và dung sai chỉ dùng cho ca thử. Chạy từ thư mục gốc bằng PowerShell.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_csi_review -v
& $py -B -X utf8 -c "from examples.workbench.csi import cases; import json; print(json.dumps(cases()['structural_revision_reconcile'], ensure_ascii=False, indent=2))"
```

| Bước | Mã tài liệu đầu vào | Kết quả cần kiểm |
|---|---|---|
| `csi_tables_import` | Xem yêu cầu K04 bên dưới. Nhập riêng K05 nếu có lần tính sau | Bốn dòng phản lực và một dòng tiết diện. Giữ mã kết quả JSON của mỗi lần nhập |
| `csi_model_audit` | `analysis_export_id`, `drawing_register_id`, `member_map_id`, `design_basis_id` | Bề rộng 0,35 m khớp 350 mm. Tờ S-203 có lỗ mở mới ở D3 bản K05. Bản tính K04 phải kiểm lại dù bề rộng khớp |
| `csi_results_compare` | `before_id`, `after_id`, `member_map_id`, `comparison_id` | Phân tích K05 trừ K04 tại C04 là 440 − 435 = +5 kN. Bỏ qua bước này nếu chỉ có một lần tính |
| `structural_revision_reconcile` | `analysis_export_id`, `receiving_table_id`, `member_map_id`, `comparison_id` | So bảng nhận với K04. C01–C03 lần lượt là 300, 350, 400 kN ở hai bên. C04 tại `received-01#5` trừ `etabs-k04#5` là 450 − 435.000 / 1.000 = +15 kN |

```json
{"product":"ETABS","version":"demo-01","source_id":"etabs-k04","mapping_id":"columns-01","units_id":"units-01","analysis_revision":"K04","scope_id":"block-b"}
```

`analysis_export_id`, `before_id` và `after_id` trỏ đến **kết quả JSON của bước nhập**. Các mã `csi-k04` và `csi-k05` được tạo sẵn trong ca độc lập. Khi chạy nối tiếp, dùng mã kết quả do Hub trả về. Giữ cả ba tài liệu nguồn, cấu hình và đơn vị trong cùng dự án để các bước sau đọc lại. Công cụ so toàn bộ dữ liệu đã chuẩn hóa với bản trích đọc lại. Riêng JSON có thể thay đổi khoảng trắng và thứ tự khóa khi nhập lại.

## Chuẩn bị bảng phẳng

Thông báo lỗi số dùng vị trí phần tử JSON tính từ 1. Với CSV và XLSX, dữ liệu bắt đầu từ dòng 2. Mã dẫn chứng `#2` vẫn chỉ dòng đầu của bảng đã quy chiếu để tiếp tục tra cứu các báo cáo cũ.

Xác minh [cách ghi số](workbench-input.md) riêng cho bảng trích và quy tắc đối chiếu. Khai `number_format` trong `mapping_id` cho bảng trích và trong `comparison_id` cho các giá trị `tolerance`. Khi chưa khai, dung sai dạng chữ `"0.005"` và `"1234.560"` được đọc là số thập phân vì nhóm đầu không thể là nhóm hàng nghìn. Chuỗi mơ hồ như `"300.000"` dừng ở khóa tương ứng, chẳng hạn `tolerance.kN`. Khóa dung sai nằm ngoài bảng nên thông báo chỉ ghi tên khóa. Khi dấu chấm thật sự phân cách hàng nghìn, dùng `{"decimal":",","thousands":"."}`. Số JSON không đặt trong dấu nháy giữ nguyên giá trị.

Người cung cấp tách phạm vi cần kiểm trên bản sao và giữ liên hệ với bảng gốc. Mỗi tệp có một hàng tiêu đề và tối đa 2.500 dòng, 32 cột, 8 MiB. Dùng CSV UTF-8 phân tách bằng dấu phẩy, XLSX một trang tính hiện hoặc JSON là mảng đối tượng cùng khóa. Excel cần giá trị tĩnh, không có ô gộp, hàng hoặc cột ẩn, công thức, macro hay liên kết ngoài. Dấu `#2` là dòng dữ liệu đầu tiên, kể cả với JSON khi quy chiếu thành bảng. Mỗi dòng phải có cùng bộ cột, ô không áp dụng để trống.

Giữ mã dạng văn bản, kể cả bước, lý trình và số hiệu có số 0 đầu. Số dùng dấu chấm thập phân, tối đa 15 chữ số phần nguyên và 9 chữ số thập phân, cho phép dấu âm hoặc dương. Để trống giá trị chưa biết. Không chèn dấu phân cách hàng nghìn. Viết `435000` cho 435.000 N.

| Nhóm | Cột và ý nghĩa |
|---|---|
| Mọi dòng | `table` tên bảng, `scope_id` phạm vi, `revision` lần sửa phân tích, `member_id` mã đối tượng bền vững, `element_id` mã phần tử hoặc nút, `value` giá trị gốc, `unit` đơn vị |
| Kết quả | `combination` mã trường hợp hoặc tổ hợp, `step` bước, `component` thành phần, `station` vị trí, `axis` hệ trục, `mode` bằng `single` khi đã xác định cùng trạng thái. Kết quả bao để `envelope` |
| Kích thước | `component` bằng `width` hoặc `thickness`. Có thể thêm `material`, `section`, `connection` để kiểm với bản vẽ |
| Cảnh báo | Loại `warning`, ghi mã cảnh báo trong `value`. Chuyển kỹ sư rà soát nhật ký phân tích |

Các cấu hình dưới đây mô tả **bảng thử đã ghép cột**. Cần kiểm lại tên cột và ý nghĩa đơn vị trên từng bản xuất của phiên bản phần mềm thực. Một nhóm bảng ngoài phạm vi sẽ hiện là chưa xác định ở bước nhập. Dòng độc lập vẫn được đọc.

| Sản phẩm | Khóa vị trí cần thêm | Loại bảng hỗ trợ ngoài `reaction`, `displacement` và `warning` |
|---|---|---|
| ETABS | `level` tầng, `grid` trục | `width`, `force` |
| SAFE | `level`, `grid`, `point` mã điểm đã đối chiếu tọa độ | `thickness` |
| SAP2000 | `node_i`, `node_j` theo chiều phần tử | `width`, `force` |
| CSiBridge | `alignment` tuyến, `span` nhịp, `stage` giai đoạn. Ghi lý trình ở `station` | `width`, `force` |

### Ba đầu vào của bước nhập

- `source_id` là bảng phẳng. `mapping_id` là tài liệu JSON chứa `product`, `version`, `scope_id` và `analysis_revision` khớp yêu cầu, cùng `model_id`, `run_id`, `exported_at` theo ISO 8601 có múi giờ, `filter` mô tả phạm vi xuất và `mass_source` nếu có. Ghi rõ giới hạn của bộ lọc.
- Trong tài liệu đó, `columns` ghép từng tên chuẩn với tiêu đề thực, ví dụ `"member_id":"UniqueName"`. Khai báo đủ từng cột, mỗi tiêu đề một lần. `tables` ghép tên bảng nguồn với loại bảng, ví dụ `{"Joint Reactions":"reaction","Frame Sections":"width"}`. Hai lần tính cần cùng sản phẩm, phiên bản, mô hình, phạm vi và khác `run_id`.
- `units_id` là tài liệu JSON khai báo đơn vị theo thành phần, ví dụ `{"Fz":"N","width":"m"}`. Mỗi dòng phải có đơn vị gốc khớp khai báo. Kết quả nhập lưu tiêu đề, cấu hình, đơn vị, SHA-256 của tệp nguồn, số dòng từng bảng và lý do chưa đọc được từng dòng.

### Ánh xạ và kiểm bản sửa

Các tài liệu JSON phụ đều có `scope_id` cùng phạm vi.

- `member_map_id` có mảng `rows`. Mỗi dòng gồm `member_id`, `element_id`, `mark`, `bim_id`, `source` chỉ vị trí căn cứ và `confirmed` bằng `true` khi người cung cấp đã xác nhận. Khi giao tải, thêm `target_id`, `target_element_id` của bên nhận. Mỗi phần tử có một dòng riêng. Không tự cộng phần tử đã chia hoặc ghép theo nhãn D3.
- `drawing_register_id` có mảng `rows`, mỗi dòng chứa `member_id`, `element_id`, `bim_id`, `sheet`, `revision`, `change`, các khóa vị trí và thuộc tính cần so với bản trích, `width` hoặc `thickness` cùng `unit`. Đối chiếu một dòng tiết diện cho từng cặp đối tượng và phần tử.
- `design_basis_id` ghi `source`, `mass_source` và mảng `required_results`. Mỗi yêu cầu nêu `member_id`, `element_id`, `combination`, `component`. Phép kiểm này xác định có dòng kết quả trong phạm vi được giao. Chênh lần sửa cần người lập tính rà lại thay đổi và người kiểm độc lập xác nhận.

### Đối chiếu số

`receiving_table_id` là bảng phẳng dùng tên cột chuẩn. Điền `table` bằng `reaction`, `member_id` và `element_id` theo mã đích, `revision` theo lần phân tích mà bên nhận đang tham chiếu. Ghi đơn vị thực nhận ở từng dòng. Dùng `comparison_id` trỏ quy tắc có nguồn như mẫu giả định sau.

```json
{
  "scope_id": "block-b",
  "source": "QT-demo#1",
  "from_axis": "Global",
  "to_axis": "Global",
  "axes_confirmed": true,
  "signs": {"Fz": 1},
  "combinations": {"U01": "U01"},
  "units": {"Fz": "kN"},
  "tolerance": {"kN": 0}
}
```

Chỉ ghép các thành phần cùng tên, vị trí, bước và tổ hợp đã ánh xạ một đối một. `axes_confirmed` cần phản ánh đối chiếu trục của kỹ sư. Không hỗ trợ xoay hệ trục, hoán vị thành phần hay nội suy trạm. `signs` có giá trị nguyên +1 hoặc −1 cho từng thành phần. Phép tính là **đích sau quy đổi trừ nguồn sau quy đổi nhân hệ số dấu**. Trị tuyệt đối của chênh lệch bằng dung sai vẫn nằm trong dung sai. So bằng số thập phân trước khi chuyển sang số JSON.

| Thành phần | Đơn vị đầu vào | Đơn vị so sánh |
|---|---|---|
| Fx, Fy, Fz, P, V2, V3 | N, kN | kN |
| Mx, My, Mz, T, M2, M3 | N·mm, N·m, kN·mm, kN·m | kN·m |
| Ux, Uy, Uz, width, thickness | m, mm | mm |

Thiếu dấu, sai tổ hợp, trục chưa xác nhận hoặc chỉ có giá trị bao thì chênh lệch để trống. Dòng không ghép được có thể xuất riêng từng phía để giữ bằng chứng. Không ghép các cực trị thành một bộ lực đồng thời. Chỉ số `matched` đếm dòng trong dung sai, `differences` đếm dòng vượt dung sai, `unresolved` đếm dòng chưa thể so. Các chỉ số này chỉ áp dụng cho nhóm kết quả đã chọn. Luôn xem cả danh sách lỗi ở bước nhập và kiểm mô hình.
