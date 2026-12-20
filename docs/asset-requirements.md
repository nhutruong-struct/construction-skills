# Phạm vi quy tắc BIM và danh mục tài sản bàn giao

`bim_rule_pack_review` có hồ sơ R34 để xác định đối tượng phải xét trước khi kiểm thuộc tính. `bim_requirements_trace` có hồ sơ R35 để đo đáp ứng dữ liệu theo danh mục độc lập do bên nhận cấp. Hai hồ sơ nhận các bảng JSON được phép dùng, có mã dự án, khu, lần sửa và SHA-256 trong manifest. Mỗi bảng dùng `id` riêng theo dòng và `source` chỉ đến hồ sơ gốc. Ngày dùng `YYYY-MM-DD`. Đây là kết quả đối chiếu để người phụ trách xác nhận trên bản trích được cấp.

## R34 · Xác định mẫu số

| Bảng | Trường nghiệp vụ ngoài `id` |
|---|---|
| `rules` | `rule_id`, `rule_revision`, `class_revision`, `kind`, `selector`, `tests`, `current`, `issued_on`, `approved`, `source` |
| `objects` | `object_id`, `kind`, `type_id`, `level`, `room`, `serial`, `source` |
| `classifications` | `object_id`, `class_revision`, `classification`, `verified`, `source` |
| `properties` | `object_id`, `type_id`, `level`, `class_revision`, `instance`, `type`, `source` |
| `exceptions` | `object_id`, `rule_id`, `rule_revision`, `field`, `approved`, `approved_by`, `issued_on`, `expires_on`, `source` |

`objects` là danh mục độc lập với bản trích thuộc tính. `selector` liệt kê mã phân loại thuộc phạm vi. Mỗi gói có một quy tắc đang xét (`current=true`) và có thể kèm bản trước cùng `rule_id`, ngày ban hành sớm hơn. Đối tượng sai loại hoặc có phân loại đã xác nhận nằm ngoài bộ lọc được ghi ngoài phạm vi. Thiếu hoặc mâu thuẫn ở danh mục hoặc phân loại giữ đối tượng ở mục chưa xác định.

Mỗi dòng `tests` có `field`, `kind`, `unit`, `level`. `kind` là `text`, `integer`, `number`, `boolean` hoặc `date`. `level` là `type` hay `instance`. `unit=null` cho trường không đơn vị. `properties.type` và `properties.instance` là các bản đồ thuộc tính theo tên trường. Mỗi giá trị có dạng `{"value": 60, "unit": "min"}`. `serial` trong danh mục có thể là `null` cho đối tượng như tường. Khi kiểm thuộc tính sê-ri của thiết bị, giá trị còn phải khớp danh mục. Ngoại lệ gắn đúng đối tượng, trường, lần sửa quy tắc, thời gian và người xác nhận. Ngoại lệ không thay danh tính theo sê-ri.

`summary.applies` là mẫu số. `summary.passed` là số đối tượng áp dụng đã đạt, kể cả ngoại lệ có căn cứ. Đối tượng áp dụng thiếu căn cứ đọc thuộc tính vẫn nằm trong mẫu số và vào `unchecked`. `data.changed_scope` liệt kê các mã đổi nhóm giữa hai bản. Giao phạm vi, lỗi và ngoại lệ cho quản lý thư viện, nhóm dựng hình và BIM Manager kiểm trên bản trích.

## R35 · Kiểm theo sổ độc lập của bên nhận

| Bảng | Trường nghiệp vụ ngoài `id` |
|---|---|
| `requirements` | `requirement_id`, `requirements_revision`, `register_id`, `register_revision`, `package_id`, `package_revision`, `file_revision`, `milestone`, `criterion`, `goal`, `threshold_percent`, `fields`, `rule_id`, `rule_revision`, `approved`, `approved_by`, `issued_on`, `source` |
| `register` | `asset_id`, `register_id`, `register_revision`, `serial`, `level`, `room`, `system_name`, `issued_by`, `independent`, `source` |
| `delivery` | `asset_id`, `requirement_id`, `requirements_revision`, `package_id`, `package_revision`, `file_revision`, `milestone`, `serial`, `level`, `room`, `system_name`, `fields`, `source` |
| `exceptions` | `asset_id`, `requirement_id`, `requirements_revision`, `field`, `approved`, `approved_by`, `issued_on`, `expires_on`, `source` |
| `rule_evidence` | `asset_id`, `serial`, `level`, `room`, `rule_id`, `rule_revision`, `class_revision`, `outcome`, `project`, `scope`, `source` |

Mỗi gói kiểm một yêu cầu đã có người xác nhận. Chép danh mục đúng lần sửa từ phía bên nhận và xác nhận `independent=true` trên các dòng đã kiểm. `requirements.fields` chỉ điều kiện `field`, `kind`, `unit`. `delivery.fields` có giá trị và đơn vị theo mẫu của R34. `rule_id` và `rule_revision` có thể cùng là `null` khi yêu cầu chỉ so dữ liệu giao. Nếu cần bước R34, đưa kết quả `data.asset_evidence` của đúng dự án, khu, thiết bị, vị trí và lần sửa quy tắc vào bảng `rule_evidence` sau khi mở lại kết quả đã lưu.

Thiếu hoặc mâu thuẫn danh mục độc lập làm trống tỷ lệ. Khi danh mục đủ căn cứ, đếm một tài sản hợp lệ nếu đúng mã, sê-ri, tầng, phòng, hệ, mốc, gói, lần sửa và các trường bắt buộc. Dòng giao lặp giống toàn bộ dữ liệu và nguồn chỉ tính một lần. Dòng mâu thuẫn giữ chờ riêng tài sản đó. Tài sản ngoài danh mục được liệt kê riêng. So ngưỡng trước khi làm tròn tỷ lệ hiển thị. `data.assets` giữ từng thiết bị đạt cùng nguồn và lần sửa giao. `data.missing_assets` giữ mã còn thiếu hoặc phải xác minh. Đại diện chủ đầu tư và bộ phận vận hành kiểm danh sách và xác nhận tiêu chí thí điểm.

## Đối chiếu ngoại tuyến

`wall_scope()` cho 12 tường. W01 có 6 đối tượng thuộc phạm vi, W02 thêm W07 nên có 7. W02 còn 4 ngoài phạm vi, 1 chưa rõ phân loại, 5 đạt và 2 lỗi. Tỷ lệ trong phạm vi là 5/7 = 71,428571%.

`asset_change()` cho hai pha giả lập. Ở mỗi pha, chạy R34 với bảng pha đó rồi chuyển `data.asset_evidence` vào `R35.rule_evidence` trước khi chạy R35. Bản P01/R2/V02 đủ 47/50 = 94%, dưới ngưỡng 95%. Bản V03 có thêm EQ-48 nên đủ 48/50 = 96%. Dòng lặp EQ-01 chỉ góp một thiết bị. EQ-01/SN01 tại L1 đổi phòng P101 sang P201, EQ-02/SN02 tại L2 giữ P102. EQ-49 và EQ-50 vẫn thiếu. `cases()` có các biến thể độc lập cho quy trình trả và nhận lại từng dòng. Các phép thử dùng bảng trích giả, còn việc đối chứng trên IFC, danh mục bên thuê và hồ sơ vận hành cần dữ liệu được phép riêng.

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_asset_requirements
```
