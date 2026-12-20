# Kiểm tra tham số Revit theo yêu cầu dự án

Mục tiêu là lập phiếu sai khác trên bản trích của **một tài liệu, một lần sửa**. Việc rà chỉ đọc dữ liệu. Không sửa, lưu hay đồng bộ mô hình.

## Chuẩn bị phạm vi và quy tắc

1. Ghi mã tài liệu, lần sửa, tầng, khu vực, nhóm đối tượng và cách lấy mẫu. Tách riêng từng tệp liên kết vì hai tài liệu có thể dùng cùng ID phần tử.
2. Lấy tên tham số, cấp gán và danh mục giá trị từ yêu cầu thông tin của dự án. Ghi nguồn và phiên bản. Nếu thiếu quy tắc, ghi việc cần xác minh với người phụ trách. Không suy ra danh mục từ các giá trị thường gặp.
3. Nếu có RevitBridge, làm theo [hướng dẫn chọn phiên và đọc mô hình](../SKILL.md). Dùng `revit_list_available_targets` để khớp mã tiến trình (PID), giờ khởi động và tài liệu. Đối chiếu `revit_get_current_target`, `revit_get_document_state` và `revit_get_current_view_info` trước khi lấy mẫu. Dừng nếu đích không rõ, thay đổi hoặc bị từ chối.
4. Dùng `revit_get_selected_elements` cho tập đã chọn hoặc `revit_ai_element_filter` với `select: false` cho nhóm được giao. Tra đúng các ID vừa lấy bằng `revit_get_element_details` và `revit_get_element_parameters` nếu có. Kiểm tra đích trả về, số lượng, giới hạn lấy mẫu và phần dữ liệu bị cắt. Nếu chỉ có bản trích được phép dùng, ghi rõ nguồn và thời điểm trích.

Phân biệt tham số gán cho từng phần tử (Instance) và tham số gán cho cả loại (Type). Với tham số dùng chung, đối chiếu mã định danh GUID tại nguồn. Giữ từng mục trong danh sách tham số để phát hiện tên trùng. Không gộp theo tên hay lấy giá trị đầu tiên.

## Ví dụ giả định

Phiếu mẫu yêu cầu mã tường `Mark` thuộc danh mục `A1`, `A2` và mã cửa `Mark` có giá trị. Hai yêu cầu này chỉ dùng cho ví dụ. Bản trích có ba tường.

```json
{
  "elements": [
    {"element_id": "123", "category": "Walls", "parameters": [{"name": "Mark", "value": "A1"}]},
    {"element_id": "124", "category": "Walls", "parameters": [{"name": "Mark", "value": "B1"}]},
    {"element_id": "125", "category": "Walls", "parameters": []}
  ],
  "rules": [
    {"category": "Walls", "name": "Mark", "allowed_values": ["A1", "A2"]},
    {"category": "Doors", "name": "Mark", "allowed_values": []}
  ]
}
```

Hàm Python `review(elements, rules)` trong `servers/revit_parameter_review.py` nhận hai danh sách trên. Hàm chỉ trả các phát hiện. Tường `123` khớp quy tắc nên không có dòng riêng.

| Đối tượng | Mức | Phát hiện | Việc người kiểm cần làm |
| --- | --- | --- | --- |
| 124 | warning | Mã B1 ngoài danh mục | Đối chiếu bảng mã đang áp dụng. |
| 125 | warning | Thiếu Mark trong bản trích | Kiểm tra cấp gán và dữ liệu đã lấy cho ID 125. |
| Doors | info | Chưa thấy cửa trong mẫu | Kiểm tra bộ lọc và phạm vi được giao trước khi kết luận về cửa. |

## Cách đọc và bàn giao

- Dùng đúng tên nhóm (`category`) và tên tham số (`name`) trong cả hai danh sách. Mỗi cặp chỉ có một quy tắc. ID và giá trị là chuỗi. Danh sách `allowed_values` rỗng chỉ yêu cầu có giá trị. Chuỗi rỗng hoặc chỉ có khoảng trắng luôn bị báo trống. Các giá trị khác được so chính xác, kể cả chữ hoa, chữ thường và khoảng trắng.
- Khi trùng ID, bỏ qua mọi bản ghi của ID đó và kiểm lại nguồn trích. Khi một tham số cần rà có nhiều mục cùng tên, ghi nhận tên trùng kể cả khi các giá trị giống nhau. Xác minh cấp gán và GUID trước khi kết luận.
- Mỗi dòng có `subject` (ID hoặc nhóm), `rule` (mã phát hiện), `outcome` (mức) và `detail` (diễn giải). Danh sách rỗng chỉ có nghĩa là chưa phát hiện sai khác theo quy tắc trên mẫu đã đọc. Hàm không kiểm đơn vị, cấp gán, GUID hay độ đầy đủ của toàn mô hình.
- Nếu dữ liệu sai cấu trúc, thiếu bộ quy tắc hoặc trùng quy tắc, hàm báo `ValueError` kèm mã lỗi. Kiểm tra lại bản trích và nguồn quy tắc. Dấu `…` ở cuối diễn giải cho biết cần xem giá trị đầy đủ tại nguồn. Nếu vượt 20.000 phát hiện, chia lô và kiểm trùng ID trên toàn bộ bản trích.
- Ghi vào phiếu bàn giao nguồn quy tắc, phạm vi thực đọc, số phần tử, giới hạn lấy mẫu, các ID cần tra lại và người kiểm. Khi chia lô, tổng hợp phạm vi các lô trước khi kết luận nhóm nào chưa được kiểm.
