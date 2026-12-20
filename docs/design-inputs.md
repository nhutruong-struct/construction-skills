# Đối chiếu khảo sát, địa chất và thiết kế

Sáu vị trí từ 21 đến 26 dùng các bản trích tại cùng một phạm vi. Kết quả là bản nháp để người phụ trách kiểm lại. Mốc, dung sai, trọng số và ngày trong [bộ mẫu](../examples/workbench/design.py) đều giả định. Không dùng chúng làm tiêu chí của công trình.

## Chạy bộ thử

Mở PowerShell tại thư mục gốc. Lệnh thứ hai in đủ bốn nguồn, đối số và chỉ số dự kiến cho ca hoàn công.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m unittest tests.test_site_design -v
& $py -B -X utf8 -c "import json; from examples.workbench.design import as_built_case; print(json.dumps(as_built_case(), ensure_ascii=False, indent=2))"
```

Trong cùng mô-đun, `cases()` có một ví dụ độc lập cho mỗi lệnh đối chiếu. `landscape_case(False)` kiểm bốn cao độ cửa và `layout_case()` kiểm xếp hạng sơ đồ. [Bài kiểm](../tests/test_site_design.py) dùng kho dự án SQLite trong bộ nhớ, có thử nguồn JSON, CSV, Excel và đọc lại báo cáo xếp hạng.

### Cấu trúc dùng chung

Thông báo lỗi số chỉ vị trí phần tử JSON tính từ 1 hoặc dòng trong bảng CSV và XLSX có tiêu đề, với dữ liệu bắt đầu từ dòng 2. Khi truy lại dẫn chứng trên báo cáo, ký hiệu `#2` luôn chỉ dòng dữ liệu đầu tiên của bảng, kể cả bảng quy chiếu từ JSON.

Mỗi đối số tận cùng bằng `_id` trỏ đến một tài liệu JSON đã đăng ký. Trong mẫu, khóa dưới `assets` là mã tài liệu và `args` là đối số. Mỗi tài liệu ghi `scope` chỉ phạm vi giao, `revision` là lần sửa của bảng nguồn, `rows` chứa các dòng. Dùng `issue` của từng dòng để ghép lần phát hành bản vẽ hoặc phiếu theo nghiệp vụ. Không trộn phạm vi. Ví dụ sau là dung sai giả định cho một đợt đo.

```json
{
  "scope": "B-demo",
  "revision": "R2",
  "rows": [
    {"survey_id": "D1", "source": "DEMO-TOL-R1", "axis": "Z", "unit": "mm", "limit": 10, "inclusive": true}
  ]
}
```

Với bảng phẳng có thể thay `rows` bằng `table_id` trỏ tới CSV UTF-8 phân tách bằng dấu phẩy hoặc XLSX một trang tính hiện. Dùng một hàng tiêu đề, tối đa 2.000 dòng, 32 cột và 8 MiB cho mỗi bảng phẳng. Để mã dưới dạng văn bản. Cột ngày dùng chữ `YYYY-MM-DD`, cờ xác nhận dùng `true` hoặc `false`. Không dùng công thức, ô gộp hay hàng ẩn. Các trường dạng danh sách hoặc đối tượng như `fit_points` và `sketch` cần nguồn JSON.

Số dùng dấu chấm thập phân, có thể có dấu âm, tối đa 12 chữ số phần nguyên và 6 chữ số phần lẻ. Giữ số 0 có căn cứ và để trống ô thiếu dữ liệu. Mã nguồn `sd-ks-observed@R2#2` chỉ tài liệu, lần sửa và dòng đầu tiên sau tiêu đề. Với JSON, quy chiếu dòng như bảng có tiêu đề.

Mỗi dòng kết quả có `recipient` chỉ người nhận việc. `matched` đếm dòng khớp, `differences` đếm sai khác xác định, `unresolved` đếm cảnh báo và dòng chưa đủ căn cứ. Những số này mô tả dữ liệu đã kiểm. Người có thẩm quyền xem nguồn, điều kiện áp dụng và phần còn chờ trước khi chuyển tiếp.

## 21 và 22 · Khảo sát và trắc đạc công trình

`survey_point_compare` ghép đúng `survey_id` và `point_id`. Cùng mã điểm ở đợt khác được giữ riêng.

| Đối số | Dữ liệu từng dòng |
|---|---|
| `observed_id`, `control_id` | Điểm đo và điểm đối chứng hoặc thiết kế. Ghi `survey_id`, `point_id`, `zone`, `benchmark` mã mốc, `crs` hệ tọa độ, `datum` hệ cao độ, `axes` bằng `XYZ`, `x`, `y`, `z` cùng `unit` là m hoặc mm |
| `transform_id` | Một dòng mỗi đợt. Ghi `survey_id`, `source`, `confirmed`, `kind` bằng `identity`, cùng mốc và hệ quy chiếu, `compare_axes` là tập trục cần xét theo thứ tự XYZ. Khi kiểm nền thiết kế, thêm mã báo cáo bình sai `adjustment` và danh sách điểm xác lập phép chuyển `fit_points` |
| `tolerance_id` | Một dòng mỗi đợt và trục cần xét, theo ví dụ trên. `inclusive` bằng true dùng cận ≤, false dùng cận <. Xét trị tuyệt đối của từng độ lệch theo cùng đơn vị |

Chỉ nhận điểm đã đưa về cùng hệ có xác nhận. Không tự hoán đổi trục hoặc tính phép chuyển hệ. Khác mốc, đảo trục hay thiếu hệ cao độ sẽ giữ chờ đợt liên quan. Kiểm những điểm độc lập ngoài tập xác lập phép chuyển. Khi đủ XYZ, phép tính từng trục là **thực đo trừ đối chứng**, quy đổi về mm. Thiếu dung sai thì vẫn giữ chênh lệch tính được và để trạng thái chưa xác định.

- `mode` bằng `control` cho ΔZ của P01–P04 lần lượt 0, +5, −10, +12 mm. Với cận mẫu ≤ 10 mm, chỉ P04 vượt ngưỡng. Đợt D2 ở sân đông thiếu hệ cao độ nên chưa ghép bề mặt. Chủ nhiệm khảo sát kiểm trước khi giao nền.
- `mode` bằng `as_built` cho P7 có ΔX, ΔY, ΔZ là +3, −2, +1 mm. P8 thiếu số đo, giữ trống cả ba độ lệch. Tổ trưởng trắc đạc cùng kỹ sư thi công xử lý.

## 23 · Địa chất và địa kỹ thuật

`geo_sample_trace` ghép theo hố, mã mẫu và chỉ tiêu. Mỗi khoảng sâu tính bằng m từ miệng hố, phải nằm trọn trong đúng một lớp.

| Đối số | Dữ liệu từng dòng |
|---|---|
| `boreholes_id` | `hole`, cao độ miệng hố `collar_m`, `layer`, `from_m`, `to_m` |
| `samples_id` | `hole`, `sample_id`, `from_m`, `to_m` và `layer` nếu có |
| `lab_reports_id` | Cùng khóa và khoảng sâu mẫu. Thêm `indicator`, `method`, `condition`, `unit`, `value`, `report_id`, `issue`, `stage` là `current` hoặc `previous`. Phiếu mới thay thế ghi `replaces` bằng mã phiếu cũ |
| `usage_id` | `hole`, `sample_id`, `indicator`, `table`, `layer`, `report_id`, `issue`, `unit`, `value` đang dùng |

M07 trùng giữa HK-02 và HK-03. Giữ hai nguồn, hai lớp đất và các bảng bị ảnh hưởng. M02 ở HK-01 tăng độ ẩm từ 18 lên 19,5%, tức +1,5 điểm phần trăm. B01 và B03 vẫn dùng phiếu cũ. Nếu khác phương pháp, đơn vị hoặc điều kiện, giữ cả hai số và để trống chênh lệch. Phòng thí nghiệm xác minh phiếu, chủ trì địa kỹ thuật kiểm trước khi giao nhóm móng. Công cụ không suy chỉ tiêu thiết kế.

## 24 · Kiến trúc

`design_room_reconcile` kiểm từng phòng trước khi tổng hợp nhóm tách hoặc gộp.

- `brief_id` và `room_schedule_id` ghi `level`, `room_id`, `issue`, `purpose`, `method` là cách đo, `area_m2` là diện tích theo m² của lần phát hành mới.
- `plans_id` có cùng trường và thêm `phase` bằng `before` hoặc `after`, mã tờ `sheet`, cờ kín ranh `closed` theo hồ sơ đã kiểm.
- `changes_id` ghi `level`, danh sách mã cũ `from_rooms`, danh sách mã mới `to_rooms`, `from_issue`, `to_issue`, `ticket`, `confirmed`. Phiếu có thể nối một phòng với chính mã đó khi đổi công năng hoặc diện tích.

`delta_m2` bằng tổng mới trừ tổng cũ của nhóm. `brief_delta_m2` bằng tổng đo mới trừ tổng nhiệm vụ. Mẫu P301 từ 30 m² tách thành P301A 12 m² và P301B 18 m². Chênh tổng bằng 0 nhưng mã P301 còn trong bảng phòng. Ranh hở, khác cách đo hoặc trùng ánh xạ thì bỏ trống chênh lệch và không trả tổng chênh chưa đủ căn cứ. Chủ trì kiến trúc xác nhận trước khi chuyển nội thất và cơ điện.

## 25 · Nội thất

`design_finish_reconcile` dùng khóa chung `level`, `room_id`, `surface`, `item` và kiểm `issue` cùng lần phát hành. Ba nguồn đầu ghi mã vật liệu `material`, mã mẫu `sample_id` và chiều dày `thickness_mm`.

| Đối số | Thông tin bổ sung |
|---|---|
| `finishes_id` | `unit` là m² hoặc cái, `plan_qty`, ngày chốt `as_of`, `needs_mep` cho biết có cần xác nhận đầu chờ |
| `drawings_id` | `sheet` chỉ tờ triển khai |
| `approvals_id` | `ticket`, `status` bằng `approved`, `valid_from`, `valid_until`. Tính cả hai ngày biên |
| `measurements_id` | `quantity`, `unit` thực đo, `mep_confirmed` khi có thiết bị. Số cái phải nguyên |

Vách V01 của P301A có VL07 trên tờ và VL09 trên phiếu. T02 có phiếu hết hiệu lực, T03 còn 12 m² theo kế hoạch nhưng thiếu số đo. Chỉ T01 với 70 m² đủ hồ sơ trình. Chủ trì nội thất rà mẫu, cơ điện kiểm đầu chờ và mua sắm nhận phần đã xác nhận.

## 26 · Cảnh quan

`landscape_interface_review` ghép `zone`, `point_id`. Ba bảng đầu cùng ghi `datum`, `benchmark`, cao độ `z` và `unit` là m hoặc mm.

- `survey_id` ghi nền khảo sát. Hố trồng cần thêm tọa độ `x_m`, `y_m`.
- `grading_id` và `details_id` ghi `sheet` và `kind` là `door`, `paving`, `drain` hoặc `plant`. Chi tiết cần `confirmed`. Khi có khối lượng, hai bảng ghi cùng `material`, bảng san nền ghi thêm `quantity`, `quantity_unit` là m, m² hoặc cây.
- Mỗi hố trồng ứng với một cây có mã `tree_id` riêng trong khu, khớp giữa san nền và chi tiết. Bảng san nền ghi `utility_ref` và `utility_state` bằng `clear` khi hạ tầng đã xác nhận. Dùng `pending` cho vị trí còn chờ.
- `tolerance_id` theo mẫu khảo sát, thay `survey_id` bằng `zone` và dùng trục Z.

Độ lệch bằng cao độ san nền trừ cao độ chi tiết, tính theo mm. Khác mốc thì giữ chờ cả khu. Thiếu một mặt cắt hoặc một trị số cao độ thì giữ chờ điểm tương ứng. Trong 16 hố, CT05 và CT06 cần hạ tầng xác minh. Tách 14 cây còn lại để QS và vận hành kiểm. Với bốn cao độ cửa, chênh 0, +5, +12 và +20 mm, chỉ C04 vượt ngưỡng mẫu 15 mm.

## Xếp hạng sơ đồ theo nhiệm vụ đã giao

`design_rank_layouts` dùng [hợp đồng có sẵn](../schemas/tools.json). Xếp hạng tối đa 200 phương án đầu vào, mỗi phương án tối đa 100 phòng chữ nhật song song trục. Đầu vào JSON dùng cùng phạm vi và cấu trúc bảng ở trên.

| Đối số | Dữ liệu |
|---|---|
| `spaces_id` | Mỗi dòng có `layout_id`, bề rộng thông thủy lối đi `clear_m` và nguồn số đo `clear_source`. Danh sách `sketch` ghi `room`, góc dưới trái `x_m`, `y_m`, bề rộng `width_m`, chiều cao hình chữ nhật trên mặt bằng `height_m` |
| `brief_id` | Mỗi phòng có `room`, `min_m2`, `target_m2` |
| `constraints_id` | Một dòng có `source`, danh sách cặp bắt buộc `required_pairs`, cặp ưu tiên `preferred_pairs`, `min_clear_m`, `target_clear_m` và `weights` gồm ba trọng số không âm `area`, `adjacency`, `circulation` có tổng dương |

Loại phương án có phòng chồng lấn, thiếu diện tích bắt buộc, thiếu cạnh chung bắt buộc hoặc lối đi dưới cận. Chạm một góc không tạo cạnh chung. Khi thiếu dữ liệu, giữ phương án riêng với trạng thái `unknown`. Chỉ phương án đủ điều kiện mới được chấm.

Điểm diện tích là trung bình tỷ số giữa diện tích nhỏ hơn và lớn hơn trong mỗi cặp thực tế và mục tiêu. Điểm tiếp giáp là tỷ lệ cặp ưu tiên có cạnh chung. Điểm lối đi là số đo chia mục tiêu và tối đa bằng 1. Lấy trung bình có trọng số, nhân 100 và làm tròn đến bốn chữ số thập phân. Điểm bằng nhau được đồng hạng. Mẫu cho 100, 100 và 62,5 điểm, tương ứng hạng 1, 1 và 3.

`options_id` trỏ đến sơ đồ đã giao cùng trọng số, kết quả và lý do loại. `feasible` và `rejected` đếm phương án được xếp hạng và phương án bị loại. Số phương án thiếu căn cứ nằm ở `unknown` trong tệp phương án. `report_id` dùng để đọc từng dòng. Lối đi dựa trên số đo đã cung cấp. Phép kiểm hình chữ nhật không thay thế rà soát hình học thực, công năng hay điều kiện an toàn.
