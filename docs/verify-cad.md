# Đối chiếu đường bao chữ nhật từ AutoCADBridge

Lệnh [`cad_check_rectangle`](../servers/cad_check_tool.py) dùng hàm [`review`](../servers/verify_cad.py) để kiểm bốn đoạn thẳng LINE đã đọc từ không gian mô hình (Model). Ca thử cần chiều rộng theo X là 4.800 mm, chiều cao theo Y là 3.000 mm, trên lớp `CS06_TEST`. Lệnh chỉ tính trên dữ liệu được cung cấp, không kết nối AutoCAD, đọc tệp hay sửa bản vẽ.

## Trích xuất dữ liệu trực tiếp

1. Trong đợt thử 0.6.0, chỉ phiên điều phối INT thao tác trên bản sao được giao. Khớp mã tiến trình (PID), tài liệu và lần sửa trước khi đọc. Dùng `dwg_get_drawing_info` đối chiếu `insunits` và `insunits_code` với quy ước vẽ 1 đơn vị bằng 1 mm. Dừng nếu đơn vị chưa rõ hoặc không khớp. Danh sách LINE tự nó không chứng minh được đơn vị.
2. Đọc lại toàn bộ lớp thử bằng `dwg_query_entities` với bộ tham số dưới đây. Giới hạn 5 giúp phát hiện đối tượng thứ năm. Không lọc theo loại hay màu để tránh bỏ sót đối tượng lạ. Dùng truy vấn thường vì chế độ phân trang không trả đủ hai đầu mút theo `include_geometry`.

   ```json
   {"layer": "CS06_TEST", "include_geometry": true, "limit": 5}
   ```

3. Chỉ tiếp tục khi truy vấn thành công, cùng tài liệu và lần sửa, không bị cắt, `count` và số phần tử trong `entities` đều bằng 4. Đối chiếu đủ bốn `handle` (mã đối tượng trong DWG) với biên nhận tạo hình. Nếu có chênh lệch, dừng để xác minh. Không chọn riêng bốn dòng thuận tiện hoặc lấy lại tọa độ từ lệnh vẽ.
4. Chép nguyên mảng `entities` vào trường cùng tên của `cad_check_rectangle`. Giữ riêng kết quả truy vấn đầy đủ để đối chiếu. Lấy hai kích thước **theo yêu cầu ban đầu**. Nếu chỉ cần gọi hàm đo trong Python, dùng cùng mảng đó.

   ```python
   from servers.verify_cad import review

   result = review(entities, "CS06_TEST", 4800, 3000)
   ```

## Đầu vào của `cad_check_rectangle`

Gửi một đối tượng JSON gồm đủ tám trường. Dùng `source` cho mã bản vẽ, `revision` cho lần sửa, `insunits` là `"Millimeters"`, `space` là `"model"` và `layer` là tên lớp cần kiểm. Điền kích thước thiết kế theo mm vào `width_mm` và `height_mm`. Trường `entities` chứa đúng bốn dòng, mỗi dòng theo một trong hai dạng sau.

| Dạng LINE | Các trường bắt buộc trên mỗi dòng | Đầu vào mẫu |
|---|---|---|
| Gốc từ `dwg_query_entities` | `handle`, `type`, `layer`, `start`, `end`, `length`, `color_index`, `extents` | [2024](../examples/field/cad-2024-raw.json) · [2025](../examples/field/cad-2025-raw.json) |
| Rút gọn | `handle`, `type`, `layer`, `start`, `end`, `length` | [2024](../examples/field/cad-2024.json) · [2025](../examples/field/cad-2025.json) |

`type` nhận `"Line"` hoặc `"LINE"`. Chỉ số màu đối tượng `color_index` là số nguyên từ 0 đến 256. Khung bao `extents` có hai điểm `min` và `max`. Mỗi điểm, kể cả `start` và `end`, có đúng ba tọa độ hữu hạn `x`, `y`, `z` từ −10¹² đến 10¹² mm. Các giá trị `length`, `width_mm` và `height_mm` phải lớn hơn 0 và không vượt quá 2 × 10¹² mm.

Lệnh từ chối trường lạ ở mọi cấp, kể cả `command`, và từ chối dòng chỉ có một trong hai trường `color_index`, `extents`. Khi gọi riêng hàm Python `review`, giới hạn số đo là trị tuyệt đối nhỏ hơn 2⁵² mm để giữ độ phân giải 0,5 mm. Hàm này chỉ kiểm hình học, lớp và mã đối tượng.

Ví dụ **mô phỏng** dưới đây minh họa một dòng gốc. Lệnh kiểm tra cấu trúc của màu và khung bao. Hàm đo trực tiếp từ `start` và `end`, không suy kích thước từ khung bao hay xác nhận màu đúng quy định dự án.

```json
{
  "handle": "A", "type": "Line", "layer": "CS06_TEST",
  "color_index": 256,
  "extents": {
    "min": {"x": -850, "y": 125.75, "z": 0},
    "max": {"x": 3950, "y": 125.75, "z": 0}
  },
  "start": {"x": -850, "y": 125.75, "z": 0},
  "end": {"x": 3950, "y": 125.75, "z": 0},
  "length": 4800
}
```

## Đọc kết quả và xử lý sai lệch

| Điều kiện kiểm | Khi cần dừng |
|---|---|
| Đúng 4 LINE trên lớp yêu cầu. So tên lớp không phân biệt hoa thường. Mỗi handle có 1–16 chữ số hệ 16, khác 0. | Thiếu trường, sai lớp, sai loại hoặc trùng mã. `A` và `00a` cùng chỉ một đối tượng. |
| Hai đầu mút có đủ số X, Y, Z hữu hạn trong hệ tọa độ thế giới (WCS). | Z khác 0, cạnh xiên, cạnh dài 0 hoặc `length` lệch quá 10⁻⁹ mm so với khoảng cách giữa hai đầu mút. |
| Bốn cạnh khác nhau nối đúng bốn góc với hai giá trị X và hai giá trị Y. Gốc X/Y tùy ý. Cho phép đổi thứ tự và đảo chiều LINE. | Hở dù chỉ 0,001 mm, trùng cạnh, cắt chéo hoặc không tạo đúng một hình chữ nhật song song hai trục. |
| Sai lệch tuyệt đối của **từng** kích thước đo so với thiết kế không quá 0,5 mm. | Ví dụ, rộng 4.800,5 mm nằm trong ngưỡng. Rộng 4.800,501 mm gây lỗi `WIDTH_DEVIATION`. |

Khi không đủ điều kiện, hàm báo `ValueError`. Kiểm lại nguồn và bản trích theo mã lỗi, không tự nối khe hở hay đổi tỷ lệ. Hàm không xác minh vị trí tuyệt đối, danh tính bản vẽ hoặc đối tượng ngoài danh sách.

Với bốn cạnh đúng kích thước danh nghĩa, hàm `review` trả kết quả mô phỏng dưới đây. Lệnh `cad_check_rectangle` trả thêm `source` và `revision`. Hàm trả số đo thực, kể cả khi lệch trong ngưỡng. Các handle được viết hoa, bỏ số 0 ở đầu và sắp theo giá trị số.

```json
{
  "status": "review_required", "write_allowed": false,
  "layer": "CS06_TEST", "handles": ["A", "B", "F", "10"],
  "line_count": 4, "corner_count": 4, "closed": true,
  "units": "mm", "width_mm": 4800, "height_mm": 3000,
  "perimeter_mm": 15600, "area_mm2": 14400000, "tolerance_mm": 0.5
}
```

Chu vi là 15,6 m, diện tích là 14,4 m². Chuyển kết quả cho người kiểm cùng nguồn và lần sửa đã đối chiếu. Trạng thái `review_required` vẫn cần người soát và không cấp quyền ghi.

## Chạy lại kiểm thử ngoại tuyến

Từ thư mục gốc, chạy [kiểm thử hợp đồng MCP](../tests/test_cad_check_tool.py) trên bốn đầu vào công khai và các trường hợp sửa có chủ đích. [Kiểm thử hình học](../tests/test_verify_cad.py) dùng dữ liệu giả định.

```powershell
.venv/Scripts/python.exe -B -m unittest tests.test_cad_check_tool
.venv/Scripts/python.exe -B -m unittest tests.test_verify_cad
```

Các bài này không mở AutoCAD. Chỉ INT ghi nhận kết quả trực tiếp sau khi đối chiếu trên phiên và tài liệu đã được giao.
