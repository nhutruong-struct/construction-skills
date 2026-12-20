# Rủi ro mốc bàn giao và so phương án nhân lực

[Ca tuần](pc-inputs.md) · [Mẫu cấu hình](../examples/workbench/options.py) · [Kiểm thử](../tests/test_schedule_analysis.py)

Kỹ sư tiến độ nhận mạng công việc còn lại và kiểm lịch với hiện trường. PM xác nhận mốc bắt buộc, các tổ có thể điều chuyển, giả định rủi ro và giá được phép dùng. Hai lệnh lưu kết quả riêng trong kho dự án. Giữ nguyên lịch gốc, đường cơ sở, số liệu thực hiện và các quyết định đã chốt.

## Khóa đầu vào

1. Dùng `schedule_id` của `schedule_import` trên bản xuất chỉ gồm phần việc từ sau kỳ chốt. Với việc đang thi công, tách thời lượng đã thực hiện và khóa phần còn lại theo quyết định có căn cứ. Không thay thời lượng lịch sử bằng dự báo. Dùng `schedule_cpm` để đối chiếu mạng trước khi tính.
2. Cả `risk_model_id` và `constraints_id` đều trỏ tới một gói JSON có bốn trường chung. `schedule_id` phải trùng mã lịch đầu vào. `as_of` là ngày chốt cuối ngày. `data_date` là ngày bắt đầu tính sau ngày chốt. `calendar_id` là mã tệp JSON lịch trong kho. Lịch có mã nội bộ khớp cột `calendar_id` của từng việc. Xem [lịch mẫu](../examples/tables/calendar.json) với thứ theo ISO từ 1 đến 7, ngày nghỉ, giờ bắt đầu, số phút làm việc và độ lệch UTC cố định.
3. Mỗi mạng có tối đa 64 việc và 512 dòng. Dùng một ca mỗi ngày làm việc, quan hệ kết thúc rồi bắt đầu (FS), độ trễ không âm tính bằng phút làm việc. Tách lịch khác, quan hệ chưa hỗ trợ, vòng lặp và ràng buộc chưa chuyển đổi trước khi chạy. Lịch tính xa nhất 3.660 ngày dương lịch.

Mỗi mẫu của `examples.workbench.options.cases()` có `args`, các gói JSON `assets` cần đăng ký theo mã và `expect` để đối chiếu. Chọn mã mới khi thay nguồn. Giữ các mã trỏ qua lại nhất quán trong cùng kho.

## Đánh giá rủi ro

Ví dụ truyền cho `schedule_risk` với bộ nguồn của `options.risk()`.

```json
{"schedule_id":"net-w30","risk_model_id":"risk-w30","milestone_id":"handover-b","trials":1000,"seed":42}
```

`milestone_id` trỏ đến JSON có `schedule_id`, `activity_id` và `target` là thời điểm đích có độ lệch UTC trùng lịch. Đo thời điểm kết thúc của đúng việc đó, kể cả khi mạng còn mũi khác. Mốc bằng thời điểm đích được tính là kịp.

Gói mô hình bổ sung `distributions` và `correlations` vào bốn trường chung. Phân bố tính theo phút làm việc nguyên. Mỗi mã công việc có đúng một cấu hình.

| Cấu hình | Cách dùng |
|---|---|
| `{"kind":"fixed"}` | Giữ thời lượng còn lại trong lịch. Dùng cho cả mốc không có thời lượng. |
| `{"kind":"uniform","low":480,"high":1440}` | Phân bố đều trên các phút nguyên từ 480 đến 1.440, kể cả hai đầu. |
| `{"kind":"triangular","low":480,"mode":960,"high":1440}` | Phân bố tam giác có giá trị thường gặp nhất 960 phút. Làm tròn đến phút gần nhất, nửa phút làm tròn lên. |

Hai dạng biến thiên cần `1 ≤ low < high`, và `low ≤ mode ≤ high` khi có `mode`. Danh sách `correlations` gồm các cặp như `{"a":"B","b":"C","rho":0.6}`. Đây là tương quan giữa hai biến chuẩn ẩn trước khi chuyển sang phân bố thời lượng bằng hàm phân phối tích lũy chuẩn. Tương quan quan sát được sau chuyển đổi có thể khác. Chỉ khai báo cặp giữa hai việc có thời lượng biến thiên. Cặp vắng có hệ số 0. Dùng `[]` khi người phụ trách xác nhận độc lập. Mô hình thiếu trường, hệ số ngoài khoảng từ −1 đến 1 hoặc ma trận tương quan không hợp lệ sẽ bị từ chối.

Mỗi lượt mô phỏng lấy mẫu theo thứ tự mã việc, tính lại mạng FS và giữ thời điểm hoàn tất mốc. `p50` và `p80` là các mốc ở hạng làm tròn lên của 50% và 80% số lượt đã sắp tăng dần. `late_trials` đếm lượt muộn. Đọc `report_id` để kiểm giả định. Chọn 100–100.000 lượt và hạt giống nguyên từ 0 đến 2.147.483.647. Tách mạng hoặc giảm số lượt nếu tích số lượt với tổng số việc, liên kết và phần tử khác 0 của nhân tử tương quan vượt 24 triệu. Mô phỏng này xét logic thời gian. Kiểm khả năng bố trí tổ ở bước riêng.

**Đối chiếu mẫu** với hạt giống 42, 1.000 lượt và mốc D lúc 16 giờ 30/07/2026 theo UTC+07. B và C có cùng biến chuẩn ẩn. C luôn ngắn hơn B 240 phút, nên tuyến A–B–D quyết định kết quả. Hạng 500 và 800 lần lượt là 1.912 và 2.204 phút làm việc. P50 vào 15 giờ 52 ngày 30/07, P80 vào 12 giờ 44 ngày 31/07. Có 486 lượt muộn. Đây là giả định kiểm thử, không dùng làm phân bố cho công trình khác.

## So lịch với tổ và mặt bằng có giới hạn

Ví dụ truyền cho `schedule_optimize` với bộ nguồn của `options.leveling()`.

```json
{"schedule_id":"pkg-w30","constraints_id":"crew-w30","objective":"finish"}
```

Chia thời gian làm việc thành các bước đều. Bước số 0 bắt đầu lúc mở ca làm việc đầu tiên. Việc từ bước 0 đến bước 4 chiếm các bước 0, 1, 2, 3. Tổ có thể bắt đầu công việc khác từ bước 4. Mỗi việc chạy liên tục theo lịch làm việc, nghỉ theo lịch chung. Chưa tách một việc thành nhiều đợt hoặc thay đổi quân số giữa chừng.

| Trường thêm trong gói ràng buộc | Ý nghĩa |
|---|---|
| `slot_minutes`, `horizon_slots`, `node_limit` | Bước tính chia hết số phút trong ca. Mọi thời lượng và độ trễ phải là bội của bước tính. Xét tối đa 512 bước và 50.000 lượt thử xếp. |
| `people_limit`, `area_limits` | Trần người đồng thời toàn phạm vi và theo từng khu vực, ví dụ `{"B":10,"C":2}`. Có thể thêm `area_unavailable_slots` như `{"B":[0,1]}` để chặn khu B hai bước đầu. |
| `crews` | Theo mã tổ. Mỗi tổ có quân số `people`, danh sách kỹ năng `skills` và các bước không sẵn sàng `unavailable_slots`. Mỗi mã là một tổ độc lập và chỉ được phân cho một việc cùng lúc. Không khai một người trong hai tổ. |
| `activities` | Mỗi mã việc có khu vực `area`, kỹ năng `skill`, bước sớm nhất `release_slot`, hạn kết thúc `due_slot`, bước bắt đầu khóa `fixed_start_slot` hoặc `null`, mã gốc `base_mode` và danh sách `modes`. Khi khóa, giữ nguyên cả phương án gốc. Dùng `release_slot` cho điều kiện chờ vật tư đã xác minh. |
| `modes` | Mỗi lựa chọn có `id`, danh sách tổ `crews`, thời lượng `duration_work_min` và tổng chi phí `cost_vnd` bằng đồng nguyên. Tối đa 12 lựa chọn mỗi việc. Phương án gốc khớp thời lượng đầu vào. Mốc không thời lượng dùng khu vực và kỹ năng `null`, danh sách tổ rỗng. |

Đối chiếu thời điểm sớm theo thời lượng gốc, điều kiện chờ và các mốc khóa trước khi cân bằng. Các ngày cơ sở từ bản nhập vẫn nằm riêng trong `baseline_start` và `baseline_finish`. Muốn áp dụng hạn bắt buộc cần khai `due_slot`. `float_min` là dự trữ theo quan hệ FS, hạn, thời điểm kết thúc lịch và mốc khóa. Phải kiểm lại nguồn lực khi thực sự dời việc.

Chọn `finish` để ưu tiên ngày xong rồi đỉnh người. Chọn `peak` để ưu tiên đỉnh người rồi ngày xong. Chọn `cost` để ưu tiên tổng chi phí đã giao, sau đó ngày xong và đỉnh người. Mục tiêu chi phí cần đủ giá cho mọi lựa chọn. Hai mục tiêu khác có thể để giá `null`, khi đó tổng tiền chưa đủ căn cứ cũng để trống. Không tự cộng chi phí chậm tiến độ hoặc phát sinh ngoài bảng.

Đọc cả `scenario_id` và `report_id`. JSON có lịch tham chiếu `baseline`, xung đột gốc, kết quả `solution`, lý do loại lượt xếp và `status`. Khi chạm giới hạn lượt xếp hoặc 2 triệu đơn vị kiểm tra, đọc `limit_reason`. Mỗi lần kiểm sức chứa tính số bước của việc nhân với một cộng số tổ.

| `status` | `feasible` | Cách hiểu |
|---|---|---|
| `optimal_on_grid` | `true` | Tốt nhất trong tập lựa chọn và lưới đã giao. |
| `unproven` | `true` | Đã có lịch thỏa điều kiện, chưa chứng minh tối ưu. |
| `infeasible` | `false` | Đã xét đủ để kết luận không có lịch trên lưới này. |
| `undetermined` | `false` | Hết giới hạn khi chưa tìm được lịch. Chưa kết luận bất khả thi. |

## Nối báo cáo tuần và kiểm mũi bị ảnh hưởng

Với [mẫu tuần](pc-inputs.md), gọi `options.leveling(controls_report_id, scope)` trong mã chuẩn bị mẫu. `controls_report_id` là **result_id** JSON của `project_controls_report`, còn `scope` lấy từ `data.scope` trong chính JSON đó. Hàm trả cặp `args, assets`. Đăng ký các gói mới trong cùng kho với kết quả tuần. Khi thay tên mã mẫu, sửa cả tham chiếu bên trong gói.

Đầu vào lịch mới có `type` bằng `controls-forward-v1`, `scope`, `controls_report_id`, `mapping` nối từng mã việc còn lại với khóa `TaskUID`, `BOQ`, `Area`, `Unit` và `rows` theo mạng FS. Việc nối từ báo cáo dùng `duration_work_min` bằng `"from_report"` ở cả lịch và từng lựa chọn. Mã lựa chọn, phương án gốc, tổng người, vị trí, giờ công cần thiết và ngày dự báo phải khớp báo cáo. Chỉ dùng ca có độ dài đồng nhất theo lịch đã kiểm. Các mũi khác, liên kết, hạn và khả năng huy động khi đổi ngày do kỹ sư cung cấp riêng. Bộ nối không suy ra quan hệ từ bảng sản lượng.

Mẫu khu B cần 320 giờ công còn lại. Phương án A dùng 8 người trong 5 ca và trễ 1 ca. Phương án B dùng thêm tổ N2 gồm 2 người trong 4 ca. Công việc khu C cần chính tổ N2 trong 1 ca nên phải chuyển từ 27/07 sang 31/07, dự trữ giảm từ 1.920 phút xuống 0. Tổng giá giả định tăng từ 8,5 lên 9,3 triệu đồng. Nếu cả hai khu phải xong trong 4 ca thì không có lịch khả thi với các tổ trên. Chuyển các điều kiện cần thay đổi cho PM, không tự điều động.

Kiểm lại bằng `.venv\Scripts\python.exe -B -m unittest tests.test_schedule_analysis`. Kết quả dùng dữ liệu tổng hợp và kho cục bộ. Chưa kiểm bằng MS Project desktop hoặc lịch thật.
