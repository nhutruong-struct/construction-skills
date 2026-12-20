# Kiểm tra lớp bản vẽ (layer) trong AutoCAD

Mục tiêu là lập danh sách chênh lệch để người phụ trách CAD xem xét. Chuẩn bị mã bản vẽ DWG, lần phát hành và bảng quy tắc lớp đúng phiên bản do dự án cung cấp. Nếu chưa có bảng quy tắc, chỉ ghi nhận hiện trạng. Không lấy ví dụ bên dưới làm tiêu chuẩn.

## Đọc bản vẽ thật qua AutoCADBridge

Chỉ đọc bản vẽ được giao. Kiểm tra các công cụ thực sự có trong phiên và dùng đúng tham số mà từng công cụ hỗ trợ.

1. Gọi `dwg_list_available_targets`. Đối chiếu năm AutoCAD, PID (mã tiến trình) và giờ khởi động. Nếu chưa phân biệt được các phiên, dừng để xác minh.
2. Nếu cần và có quyền chọn đích, gọi `dwg_switch_target` với `{"target":"pid:<PID>","verify":true}`. Thay `<PID>` bằng số đã xác minh và truyền thêm `expected_document_id` nếu biết mã tài liệu. Không ép đổi kết nối.
3. Kiểm tra kết nối bằng `dwg_health` nếu có. Gọi `dwg_get_current_target` và `dwg_get_drawing_info` để đối chiếu PID, mã tài liệu và tên DWG đang mở. Một phiên AutoCAD có thể mở nhiều bản vẽ.
4. Gọi `dwg_list_layers`. Kiểm lại PID và `_target.document_id` trong kết quả. Lấy danh sách lớp đầy đủ, ghi thời điểm đọc và giữ nguyên tên lớp. Nếu kết quả bị cắt, ghi rõ phần chưa đọc và chưa kết luận lớp nào thiếu.

Nếu thiếu công cụ đọc, sai đích, bị từ chối hoặc mất kết nối, dừng và ghi rõ lý do. Không đổi cầu nối để thử tiếp. Không tạo lớp, đổi màu, bật, tắt, khóa, rã đông hay lưu DWG trong lần rà này.

## Chuẩn bị hai danh sách

`layers` là các lớp đã đọc. `rules` là bảng yêu cầu của dự án, mỗi dòng có đủ năm trường sau.

| Trường | Cách đọc |
| --- | --- |
| `name` | Tên lớp, từ 1 đến 512 ký tự in được, không để trống. Khi so tên, chỉ bỏ qua khác biệt hoa thường. |
| `color_index` | Mã màu ACI (AutoCAD Color Index), số nguyên từ 1 đến 255. |
| `is_locked` | `true` là khóa, `false` là không khóa. |
| `is_frozen` | `true` là đóng băng, `false` là không đóng băng. |
| `is_off` | `true` là tắt lớp, `false` là bật lớp. Kiểm riêng với trạng thái đóng băng. |

Giữ các giá trị `true` và `false` ở dạng logic, không dùng chuỗi hay số 0 và 1. Nếu thiếu dữ liệu, hỏi người phụ trách để bổ sung. Không tự điền giá trị mặc định. Thông tin phụ từ bản vẽ được bỏ qua. Đưa các tiêu chí khác của dự án sang phần rà riêng.

## Ví dụ giả lập

Danh sách lớp đã đọc (`layers`)

```json
[
  {"name":"a-trục","color_index":7,"is_locked":false,"is_frozen":false,"is_off":true},
  {"name":"TẠM","color_index":2,"is_locked":false,"is_frozen":false,"is_off":false}
]
```

Bảng yêu cầu giả định (`rules`)

```json
[
  {"name":"A-TRỤC","color_index":3,"is_locked":false,"is_frozen":false,"is_off":false},
  {"name":"A-TƯỜNG","color_index":1,"is_locked":false,"is_frozen":false,"is_off":false}
]
```

Tên `a-trục` khớp với `A-TRỤC`. Có bốn phát hiện.

| Lớp | Mã kiểm tra | Mức | Nội dung bàn giao |
| --- | --- | --- | --- |
| A-TƯỜNG | `LAYER_MISSING` | `warning` | Thiếu lớp theo bảng yêu cầu. |
| a-trục | `LAYER_ACI` | `warning` | Màu đang là ACI 7, yêu cầu ACI 3. |
| a-trục | `LAYER_OFF` | `warning` | Lớp đang tắt, yêu cầu bật. |
| TẠM | `LAYER_UNLISTED` | `info` | Ngoài danh sách. Cần hỏi người phụ trách về mục đích sử dụng trước khi kết luận. |

## Đọc kết quả và bàn giao

Hàm Python nội bộ `servers.cad_layer_review.review(layers, rules)` chỉ đối chiếu hai danh sách đã cung cấp. Mỗi dòng trả về gồm tên lớp (`subject`), mã kiểm tra (`rule`), mức ghi nhận (`outcome`) và diễn giải (`detail`).

- Khi tên trùng trong bản đọc (`LAYER_DUPLICATE`) hoặc bảng yêu cầu (`LAYER_DUPLICATE_RULE`), hàm cảnh báo và bỏ qua so sánh màu, trạng thái của tên đó. Kiểm lại nguồn và xử lý dòng trùng trước khi rà lại.
- Đọc riêng cảnh báo khóa (`LAYER_LOCKED`), đóng băng (`LAYER_FROZEN`) và bật tắt (`LAYER_OFF`). Một lớp có thể có nhiều cảnh báo.
- Nếu dữ liệu sai, hàm báo `ValueError` kèm mã ngắn, chẳng hạn `BAD_ACI` khi mã màu không hợp lệ. Kiểm lại dữ liệu nguồn trước khi kết luận.
- Kết quả rỗng nghĩa là không phát hiện chênh lệch trong dữ liệu đã so. Phép rà này không kiểm tra màu riêng của từng đối tượng, trạng thái theo từng khung nhìn hay nội dung bản vẽ tham chiếu ngoài.

Khi bàn giao, ghi mã DWG, lần phát hành, thời điểm đọc, phiên bản bảng quy tắc, chênh lệch, phạm vi chưa kiểm và người cần xác nhận. Ghi rõ bản vẽ được giữ nguyên.
