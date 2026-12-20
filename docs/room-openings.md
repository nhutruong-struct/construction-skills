# Rà cửa và ô chờ đồ đóng

`design_door_reconcile` kiểm cửa R24 theo danh mục, mặt bằng và mặt đứng. Hồ sơ R25 của `design_finish_reconcile` so kích thước tủ với ô chờ thực đo. Cả hai rà các bảng đã trích và được phép dùng trong kho dự án. Người kiểm xác nhận trên bản vẽ hoặc bản trích trước khi phát hành. Bảng tủ chỉ dùng để trình kiểm và luôn có `released=false`.

## Nguồn dùng chung

Mỗi bảng là một tài sản JSON của dự án. Gói kê nguồn nêu dự án, khu, lần sửa rà soát, ngày chốt `as_of` và mã tài sản của từng bảng. Mỗi dòng có `id` riêng trong bảng và giữ số phiếu gốc tại `record`. Dùng một gói cho một phạm vi đã thống nhất. Khóa nghiệp vụ của một ô gồm `opening_id`, `level`, `room`, `room_revision`, `drawing_revision`, `sheet` và `view_id`.

| Bảng | Trường nghiệp vụ bắt buộc ngoài `id` |
|---|---|
| `room_aliases` | `old_room`, `new_room`, `level`, `before_revision`, `after_revision`, `verified_on`, `record`, `confirmed` |
| `epochs` | `epoch`, `survey_revision`, `measured_on`, `unit`, `datum`, `record`, `confirmed` |

Chỉ sử dụng đối chiếu phòng một–một đã xác nhận tại đúng tầng và cặp lần sửa, với ngày xác nhận đến ngày chốt. Mã mốc, ngày đọc, lần trích và đơn vị của số đo phải khớp bản kê `epochs`. Ngày dùng `YYYY-MM-DD`. Kích thước và tọa độ đều dùng `mm`. `required_epoch` chỉ lần đo hiện dùng. `baseline_epoch` có thể là `null` và chỉ dùng để đối chiếu quá khứ khi đủ căn cứ và sớm hơn lần hiện dùng. `room_revision` là lần sửa của mã phòng. `drawing_revision` là lần sửa tờ hoặc khung, độc lập với hai mã lần sửa trên.

## R24 · Kiến trúc

| Bảng | Trường thêm ngoài khóa ô và `id` |
|---|---|
| `door_register` | `door_id`, `width_mm`, `height_mm`, `unit`, `dimension_kind`, `swing`, `elevation_sheet`, `elevation_view`, `required_epoch`, `baseline_epoch`, `record` |
| `plans`, `elevations` | `door_id`, `width_mm`, `height_mm`, `unit`, `dimension_kind`, `swing`, `orientation_id`, `record` |
| `measurements` | `epoch`, `survey_revision`, `measured_on`, `unit`, `datum`, `width_mm`, `height_mm`, `dimension_kind`, `record` |
| `orientations` | Bảng quy ước riêng chỉ gồm `id`, `level`, `sheet`, `view_id`, `drawing_revision`, `flip`, `confirmed`, `record` |

`dimension_kind` là `clear` (thông thủy) hoặc `rough` (ô chờ). `swing` là `left` hoặc `right`. `flip=true` quy đổi chiều nhìn ghi trong trích về quy ước danh mục. Thiếu xác nhận hướng nhìn thì giữ dòng ở trạng thái chờ và để chiều quan sát đã quy đổi trống. `required_epoch=null` dùng khi yêu cầu chỉ so bộ hồ sơ tờ. So từng nguồn với danh mục và giữ hiệu số có dấu theo nguồn trong `dimensions`, trong đó số âm biểu thị nguồn ghi nhỏ hơn danh mục. `sheets_to_review` giữ tờ phải rà khi có căn cứ định vị. Chủ trì kiến trúc và nhóm triển khai nhận dòng kèm phòng, tờ, khung và phiếu, nội thất và cơ điện cùng xác nhận phần liên quan.

## R25 · Nội thất

| Bảng | Trường thêm ngoài khóa ô và `id` |
|---|---|
| `cabinets` | `item_id`, `required_epoch`, `baseline_epoch`, `unit`, `width_mm`, `height_mm`, `depth_mm`, `required_points`, `requires_power`, `power_zone`, `record` |
| `clearances` | `item_id`, `unit`, `left_mm`, `right_mm`, `top_mm`, `back_mm`, `finish_width_mm`, `finish_height_mm`, `finish_depth_mm`, `approved`, `record` |
| `measurements` | `epoch`, `survey_revision`, `measured_on`, `unit`, `datum`, `width_mm`, `height_mm`, `depth_mm`, `point_id`, `finish_state`, `record` |
| `electrical` | `item_id`, `epoch`, `unit`, `basis`, `x_mm`, `z_mm`, `approved`, `record` |

`required_points` liệt kê ít nhất hai điểm đo khác nhau. Mỗi điểm cần một dòng tại lần đo hiện dùng. Với `finish_state=rough`, trừ tổng bề dày hoàn thiện đã xác nhận theo từng trục. Với `finished`, lấy nguyên số đo. Giá trị nhỏ nhất theo từng trục là kích thước kiểm. Cộng hai khe bên với bề rộng tủ, khe trên với chiều cao và khe sau với chiều sâu. Trừ kích thước yêu cầu khỏi ô thực đo để có chênh lệch, rồi ghi `width_point` là điểm khống chế bề rộng. Nếu thiếu điểm, chuyển riêng tủ đó sang chờ và giữ các đo đạc đã có trong `measurements_mm`.

Nếu `requires_power=true`, `power_zone` ghi `[xmin,xmax,zmin,zmax]` theo góc trái dưới ô (`basis=opening_lower_left`). Đủ căn cứ mới kiểm tọa độ đầu chờ cùng ô và cùng lần đo. Giá trị đúng bằng biên vẫn nằm trong vùng xác nhận. Nếu không cần điện, đặt `requires_power=false` và `power_zone=null`. Giao chủ trì nội thất và cơ điện đối chiếu vị trí khống chế và đầu chờ trước khi xưởng nhận.

## Kiểm lại bằng mẫu ngoại tuyến

`examples.workbench.room_openings.cases()` có ba biến thể mỗi nghề. `room_change()` trả bảng của hai nghề trong tình huống chung P101 đổi thành P201 tại L1 theo phiếu PT-P101, với E1 ngày 10/07/2026 và E2 ngày 20/07/2026. D01 sai chiều trên mặt đứng sau khi quy đổi hướng nhìn. D02 giảm từ 900 xuống 850 mm, chênh −50 mm. T01 cần 1.200 + 3 + 3 = 1.206 mm, TOP đo 1.192 mm nên thiếu 14 mm. Phiếu đo sửa xác nhận TOP là 1.209 mm, BOTTOM 1.208 mm trở thành điểm khống chế, dư 2 mm. Cả hai nghề chỉ đưa tờ A-01 vào danh sách rà và giữ kết quả độc lập ở P102 trên A-02. Mẫu dùng bảng trích giả, việc đọc tự động PDF, CAD và Revit nằm ngoài phép so này.

```powershell
.\.venv\Scripts\python.exe -B -m unittest tests.test_room_openings
```
