# Đối chiếu thay đổi và phối hợp mô hình

Các lệnh dùng bản trích đã đăng ký trong cùng dự án. Chúng không mở Revit, không chạy kiểm va chạm, không thay đổi mô hình hoặc đóng vấn đề BCF. Các trị số trong [bộ mẫu](../examples/workbench/coordination.py) là giả định. Giao kết quả cùng các nguồn đã dùng cho người phụ trách kiểm trước khi chuyển bước.

## Chạy kiểm ngoại tuyến

Trong PowerShell ở thư mục gốc, lệnh thứ nhất sau khi đặt biến chạy [bài kiểm](../tests/test_design_coordination.py). Lệnh còn lại in dữ liệu mẫu của ca sáu đèn.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_design_coordination -v
& $py -B -X utf8 -c "from examples.workbench.coordination import change_case; import json; print(json.dumps(change_case(True), ensure_ascii=False, indent=2))"
```

Mỗi mã trong `args` trỏ đến một tài liệu JSON được liệt kê trong `assets`. Dùng [cấu trúc bảng chung](design-inputs.md) gồm `scope` chỉ phạm vi, `revision` chỉ lần sửa nguồn và `rows` là danh sách dòng. Bảng phẳng có thể dùng `table_id` trỏ đến CSV hoặc XLSX thay cho `rows`. Các trường danh sách như `targets`, `points` và `span_ids` cần JSON. Mã dạng văn bản, số thập phân dùng dấu chấm. Giữ trống phần chưa biết. Không ghép khác phạm vi.

Các dòng xuất có mã nguồn, lần sửa và số dòng theo quy ước có hàng tiêu đề. Ví dụ `dc-door-after@B#2` là dòng đầu tiên của bản B. Mỗi dòng có cột `recipient` ghi người kiểm. Các chỉ số `matched`, `differences`, `unresolved` đếm dòng khớp, sai khác đã tính và dòng còn chờ. Với hồ sơ liên bộ môn, các dòng kiểm mốc, cặp và vấn đề được đếm riêng.

## 28 · Đầu nối cơ điện

`mep_connection_reconcile` ghép ba bảng theo `system` (hệ), `equipment` (thiết bị), `point` (đầu nối) và `parameter` (đại lượng). Cả ba bảng phải có `direction`, `location`, `issue`, `value`, `unit`. Giữ chiều gió `supply` hoặc `return` cho các miệng gió. Với đầu nối máy, ghi `manufacturer` ở cả ba bảng. Cấp điện cần thêm `panel` và `circuit` chỉ tủ và mạch.

| Đối số | Thông tin riêng |
|---|---|
| `schematic_id` | Tờ sơ đồ `sheet` theo lần phát hành đã ghi |
| `schedule_id` | Bảng thiết bị hoặc đầu cuối. Với thiết bị, `vendor_ref` chỉ nguồn thông số hãng đã dùng khi lập bảng |
| `model_extract_id` | Bản trích có `element_id` chỉ phần tử trong mô hình |
| `unit_rules_id` | Một dòng cho từng `parameter`, ghi `source`, `unit` đích, `tolerance` theo đơn vị đích và `confirmed` |

| Đại lượng | Quy đổi |
|---|---|
| `flow` | Giữ L/s hoặc lấy m³/h chia 3,6 |
| `power` | Giữ kW hoặc lấy W chia 1.000 |
| `voltage` | V |
| `drain`, `opening`, `clearance` | Đường kính thoát ngưng, kích thước lỗ chờ, khoảng tiếp cận theo mm. Đổi từ m bằng cách nhân 1.000 |

Tính riêng **bảng trừ sơ đồ** và **mô hình trừ sơ đồ**. Trị tuyệt đối của cả hai chênh lệch phải không vượt dung sai đã giao. Khi khác lần sửa, khác chiều, sai tủ hoặc thiếu căn cứ thì giữ số gốc và để trống chênh. Chỉ tổng hợp lưu lượng trong từng hệ và chiều khi các dòng có thể so được. Tổng trong `data.flow_totals` giúp kiểm chéo từng bảng, không thay thế kiểm từng miệng gió.

- `mep_case()` có AHU-03 đổi hãng từ H1 sang H2. Tờ điện E-01 và thoát ngưng P-01 còn ở A trong khi bảng máy đã sang B. Chuyển hai dòng cho chủ trì điện và cấp thoát nước. Chuyển vướng lỗ chờ cho kết cấu và khoảng tiếp cận cho kiến trúc. Người phụ trách xác nhận mã trước khi giao vận hành.
- `mep_case(True)` có D01–D04 cùng chiều cấp. D02 có 216 m³/h tương đương 60 L/s trong mô hình và 50 L/s trên sơ đồ. Chênh +10 L/s. Ba đầu còn lại khớp. Tổng theo thứ tự sơ đồ, bảng và mô hình là 230, 230 và 240 L/s.

## 29 · Đối chiếu phiếu việc với hai bản trích

`revit_change_reconcile` kiểm toàn bộ nhóm được giao. Dùng ID bền vững của phần tử, tách khỏi số nội bộ có thể thay đổi. Dữ liệu đầu vào do người lập trích xuất. Công cụ chỉ kiểm các trường đã khai trong phạm vi này.

| Đối số | Dữ liệu |
|---|---|
| `scope_id` | Một dòng có `document_id`, `group`, `crs`, `ticket`, `kind`, `before_revision`, `after_revision`, số phần tử dự kiến `expected_count`, toàn bộ ID `elements` và ID được giao sửa `targets` |
| `before_id`, `after_id` | Hai bảng đúng cặp `revision`. Mỗi dòng ghi `document_id`, `group`, `element_id`, `level`, `host`, `family`, `type_id`, `crs`, `axes` bằng `XYZ`, `x`, `y`, `z`, `unit` bằng `mm`. Cờ `complete` phản ánh tình trạng đủ dữ liệu của bản trích |
| `ticket_id` | Một dòng cho từng đích, gồm `element_id`, `document_id`, `ticket`, `kind`, `before_revision`, `after_revision`, `confirmed` và giá trị cần thay đổi |

Với `kind` bằng `parameter`, ba bảng và phạm vi ghi `parameter`, `value_unit` (hoặc `text` khi so chuỗi). Phiếu và hai bản trích ghi `value` cùng `binding` là `instance` cho từng phần tử hoặc `type` cho cấp loại. Phiếu thí điểm chỉ áp dụng cho từng phần tử. Đổi giá trị ở cấp loại sẽ khoanh cả nhóm cùng `type_id` để kiểm lại. Với `kind` bằng `move`, phiếu ghi `dx_mm`, `dy_mm`, `dz_mm`. Sai lệch bằng độ dời thực tế sau trừ trước, sau đó trừ độ dời yêu cầu.

- `change_case()` lấy phiếu A17, kiểm ba cửa đổi trong nhóm 18. Còn 15 cửa ngoài phạm vi giữ nguyên. Nếu giá trị cấp loại thay đổi, toàn bộ 18 cửa cùng loại phải kiểm lại.
- `change_case(True)` yêu cầu L01–L04 dời +150 mm theo X. L04 chỉ dời +130 mm nên sai lệch −20 mm. L05 và L06 giữ nguyên.

`complete` trong kết quả chỉ mức đầy đủ của gói. `verified` chỉ bằng true khi toàn bộ dòng khớp trong phạm vi kiểm. Thiếu bản trích, sai tài liệu, trùng ID hoặc thiếu nhóm thì chặn kết luận cả gói. Đổi host, Family, Type, tầng hay giá trị ngoài phạm vi cần trưởng nhóm dựng hình kiểm trước khi giao điều phối BIM.

## 30 · Kiểm điều kiện ghép mô hình

`bim_federation_preflight` kiểm từng mô hình rồi xét cặp bộ môn và phạm vi lượt kiểm cũ.

| Đối số | Dữ liệu |
|---|---|
| `manifest_id` | Mỗi mô hình có `model_id`, `discipline`, `owner`, `present`, `revision`, `expected_revision`, `crs`, `datum`, `axes` bằng `XYZ`, `unit` là m hoặc mm, danh sách mốc chung `points` |
| `control_id` | Dòng đối chứng dùng `model_id` bằng `REF`, thêm `source`, `independent` và `limit_mm` theo hồ sơ. Dòng mô hình dùng mã mô hình và `revision`. Cả hai có `point_id`, `crs`, `datum`, `axes`, `unit`, `x`, `y`, `z` |
| `clash_matrix_id` | `test_id`, `model_a`, `model_b`, `revision_a`, `revision_b`, `zone`, mã bộ lọc `selection`, `owner`, `run_id`, `complete` và số va chạm đã báo `clashes` |
| `previous_scope_id` | Mỗi vấn đề BCF có `issue_id`, `test_id`, `model_a`, `model_b`, `zone`, `selection`, `owner`, `run_id` kỳ trước |

Lấy tọa độ mô hình trừ tọa độ đối chứng theo từng trục. So giá trị tuyệt đối lớn nhất trong ba trục với cận đã giao, tính cả trường hợp bằng cận. Phải xác minh đủ điểm độc lập và cùng hệ. Cặp cần đúng thứ tự, lần sửa và phạm vi. Một lượt mới đủ nguồn chỉ cho phép chuyển vấn đề sang danh sách cần người đối chiếu. Không suy trạng thái đã xử lý từ tổng số va chạm.

Trong `federation_case()`, thiếu mô hình ống nên dù số va chạm ghi 0, cả 8 vấn đề vẫn chờ. Trong `federation_case(True)`, mốc M03 của cơ điện có X bằng 140,030 m và đối chứng là 140,000 m. Chênh +30 mm vượt cận giả định 10 mm. Hai mô hình còn lại khớp. Chủ trì bộ môn bổ sung nguồn, điều phối BIM kiểm lại đúng cặp và phạm vi trước khi chuyển quản lý BIM.

## Phương án kết cấu do kỹ sư cung cấp

`design_structural_options` dùng [hợp đồng sẵn có](../schemas/tools.json). Xem `options_case()` trong bộ mẫu. Mỗi phương án được trình bày bằng lưới trục, nhịp và tải đầu vào. Không có xếp hạng, tính nội lực hay kết luận chịu lực.

- `grid_id` ghi `span_id`, `axis_a`, `axis_b`, `length`, `unit` là m hoặc mm, `source`. Báo cáo giữ chiều dài gốc trong tệp giả thiết và quy đổi nhịp sang m trong bảng so.
- `basis_id` ghi từng `option_id`, `system`, `material`, `source`, `approved`, `approved_by`, `grid_revision`, `loads_revision`, các danh sách `span_ids`, `load_cases`, `assumptions` và `not_checked`. Thông tin xác nhận cần do người phụ trách cung cấp.
- `loads_id` ghi `span_id`, `load_case`, `value`, `unit` là kN, kN/m hoặc kN/m², `direction`, `source`, `confirmed`. Giữ riêng từng loại tải. Không cộng hoặc tự chuyển giữa tải tập trung, tải đường và tải diện.

`options_id` trỏ đến bảng so theo phương án và danh sách thiếu. `assumptions_id` giữ các nguồn, mã băm, giả thiết và phần chưa tính. `report_id` ghi từng mục cần xử lý. Khi thiếu căn cứ đã duyệt thì giữ chờ phương án đó. Chủ trì kết cấu quyết định phương án đưa đi phân tích.
