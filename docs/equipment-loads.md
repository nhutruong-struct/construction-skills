# R27 · Từ phiếu thiết bị đến gối và bảng gán tải

[Phiếu nghề](roles-design-plan.md#audit-27) · [Quy trình CSI](roles-specialist-plan.md#csi) · [Nhập bảng phẳng](csi-inputs.md) · [Mẫu thiết bị](../examples/workbench/equipment_loads.py) · [Bộ kiểm](../tests/test_equipment_loads.py)

Kỹ sư kết cấu nhận bảng thiết bị của chủ trì cơ điện, sơ đồ gối có tỷ lệ đã xác nhận và bảng tải đã gán. Trước khi dùng một kết quả, đối chiếu chính xác mô hình, lần xuất, cấu hình và biên nhận lần chạy. Báo cáo chỉ giúp truy ngược dữ liệu. Người lập tính và người kiểm độc lập xác nhận phần được dùng tiếp. Công cụ không mở phần mềm, không chạy phân tích và không xác nhận sức chịu tải.

## Kiểm một máy đổi quy cách

Mẫu khu B có hai máy. Phiếu EQ-01 ở L1 đổi từ 10 kN tại M01 lên 13,2 kN tại M02. Kỹ sư đã cung cấp tỷ lệ cho S11 và S12. Lấy lực theo phiếu phân bổ cho gối trừ lực đã gán sau quy đổi dấu và đơn vị.

| Thiết bị | Gối → dòng tải | Tỷ lệ | Theo M02, kN | Đã gán K04, kN | Chênh, kN | Đã gán K05, kN |
|---|---|---:|---:|---:|---:|---:|
| EQ-01 · L1 | S11 → L11 | 60% | 7,92 | 6 | +1,92 | 7,92 |
| EQ-01 · L1 | S12 → L12 | 40% | 5,28 | 4 | +1,28 | 5,28 |
| EQ-02 · L2 | S21 → L21 | 100% | 8 | 8 | 0 | 8 |

EQ-02 giữ phiếu M01 trong cả ba bộ. Với EQ-01, nếu đổi chỗ hai lực thì tổng vẫn bằng 13,2 kN nhưng từng gối đều lệch. Xem `data.supports` theo `equipment_id`, `level`, `support_id` và `assignment_id`. Mã thiếu ánh xạ, vị trí hoặc trục khác nhau thì để trống chênh lệch. Không phân đều tải khi thiếu tỷ lệ.

## Hồ sơ bổ sung của csi_model_audit

Dùng `source_id` của bản kê `review-r27-v1`, vai trò `vn-structural-engineer`. Bản kê ghi dự án, khu vực, ngày rà, lần sửa và mã từng bảng đã được phép đọc. Mỗi dòng có `id` riêng. Cách gọi bằng bốn mã nguồn của bản trích CSI vẫn dùng cho đối chiếu tiết diện và bản vẽ.

| Bảng | Nội dung cần khớp |
|---|---|
| `model` | Một dòng có mã mô hình, `project`, `scope`, `product`, `version`, `revision`, `run_id`, `exported_at`, `axis`, `component`, `sign`, `unit`, `load_case`, `combination`, `step`, `confirmed_by`. |
| `equipment` | Mã máy, `level`, `source`, `issue`, `axis`, `component`, `load_case`, `quantity_kind`, `value`, `unit`. Lực dương theo chiều đã thống nhất dùng `force` và N hoặc kN. Khối lượng dùng `mass` và kg, cần hệ số dương `kn_per_kg` cùng căn cứ `factor_source` do kỹ sư cung cấp. |
| `supports` | Mỗi gối có `equipment_id`, `equipment_source`, `equipment_issue`, `level`, `model_id`, `member_id`, `element_id`, `station`, `axis`, `component`, `load_case`, thông tin vị trí theo phần mềm, `share_pct` và `confirmed_by`. Tổng tỷ lệ từng thiết bị phải đúng 100%. |
| `assignments` | Một dòng cho mỗi `support_id`. Khớp mã máy, vị trí, phần tử, trục và trường hợp tải với gối. `value` có dấu, `unit` khớp khai báo của mô hình. Dùng hệ số dấu nguyên +1 hoặc −1 cho thành phần lực được chọn. |
| `runs` | Một biên nhận có mã lần tính, `model_id`, cấu hình và lần sửa tương ứng, `calculated_at`, `status=completed`, `confirmed_by` và `assignments_sha256`. Thời điểm tính, xuất có múi giờ. |

Đối chiếu dấu SHA-256 của mảng dòng tải đã sắp theo `id`, mã hóa bằng `servers.storage.encode`. Dấu ghi trong biên nhận phải lấy từ hồ sơ tại thời điểm tính. Tự thay dấu trên biên nhận cũ không chứng minh đã tính lại. Mẫu `pending` đã sửa đúng hai gối nhưng vẫn mang biên nhận K04. Kết quả báo `stale=1`, `results_ready=false`. Với bảng khớp và lần tính tương ứng, `results_ready=true` chỉ cho phép chuyển sang bước đối chiếu dữ liệu kết quả trong phạm vi này.

## Phát lại bốn sản phẩm

[Chuỗi thử](../examples/workbench/csi_chain.py) dùng kho SQLite trong bộ nhớ, hai bản trích K04 và K05 trên mỗi sản phẩm. Cấu hình thử có `requires_load_check=true`, `project` và `load_evidence` gồm năm bảng nêu trên. Biên nhận còn có `output_sha256` của tệp kết quả đúng lần xuất. Dùng cùng nguồn cho cả lần nhập và lần đọc lại. Bản trích cũ chưa có nhóm trường này chỉ kiểm các dữ kiện trong [đặc tả ban đầu](csi-inputs.md).

| Sản phẩm | Vị trí kiểm riêng | K05 trừ K04 tại C04, kN |
|---|---|---:|
| ETABS | Tầng, trục và điểm đã đối chiếu với nhóm móng | +5 |
| SAFE | Tầng, trục, điểm nhận tải | −10 |
| SAP2000 | Nút đầu I và cuối J theo đúng chiều phần tử | +2 |
| CSiBridge | Tuyến, nhịp, giai đoạn và lý trình | −1 |

Ở lượt giao K04, `structural_revision_reconcile` nhận `analysis_export_id` của lần nhập ETABS và `receiving_table_id` của lần nhập SAFE. Cấu hình SAFE ghi `receiving_from` trỏ đúng mã kết quả ETABS đó. Dùng điểm đã ghép và bảng quy ước của hai bên. Ba dòng khớp, C04 lệch 450 − 435.000 / 1.000 = +15 kN theo chiều bên nhận trừ bên giao. Đây là phép so khác với K05 trừ K04. Tờ K05 có thay đổi D3 vẫn chờ kiểm dù bề rộng khớp.

```powershell
& .\.venv\Scripts\python.exe -B -m examples.workbench.csi_chain
& .\.venv\Scripts\python.exe -B -m unittest tests.test_equipment_loads
```

Các mã, bảng, tỷ lệ và lần chạy đều là dữ liệu giả. Nhánh này xét một thành phần lực và một trường hợp tải đã khai, chưa đổi cơ sở trục, nội suy vị trí, chia lại gối chung hoặc xác minh giấy phép phần mềm. Để thử tại đơn vị cần hai lần xuất có nhật ký, quy ước và bảng đối chứng riêng của từng sản phẩm.
