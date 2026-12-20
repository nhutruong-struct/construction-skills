# Kiểm tra kích thước tường trong Revit trước khi đo bóc khối lượng

Hàm [`review`](../servers/verify_revit.py) kiểm một tường thẳng, đứng, mặt chữ nhật, đỉnh tự do. Hàm chỉ dùng dữ liệu đã trích, không mở tệp, kết nối Revit hay sửa mô hình. Kết quả đo là diện tích **một mặt** và thể tích **chưa trừ lỗ**. Người phụ trách đo bóc (QS) cần kiểm lại lỗ mở, mã công việc và quy tắc khấu trừ.

## Thu thập dữ liệu thật

Trong đợt 0.6.0, chỉ INT kết nối và ghi biên nhận theo [hướng dẫn RevitBridge](../skills/live-revit/SKILL.md). Trước khi ghép các kết quả, đối chiếu mã tiến trình (PID), tài liệu, lần sửa và đích `_target`. Dừng nếu phản hồi lỗi, bị cắt, đổi tài liệu hoặc chưa rõ kết quả. Một ID phần tử có thể xuất hiện trong nhiều tài liệu. Hàm không xác minh được phiên Revit.

1. Lấy ID phần tử từ danh sách được giao hoặc biên nhận tạo tường. Lấy ID tầng, ID loại và kích thước cần đạt từ yêu cầu gốc. Giữ riêng các giá trị này trong `expected`. Nếu lấy luôn số đo vừa đọc làm mốc, phép so sánh sẽ không phát hiện sai thiết kế.
2. Đọc lại đúng ID bằng ít nhất một trong hai công cụ dưới đây. Nên lấy cả hai để kiểm chéo. Truyền đối tượng kết quả đã giải mã, mảng `elements` có đúng một dòng hoặc chính dòng đó. Nếu tách dòng, kiểm số lượng và lỗi của toàn phản hồi trước khi tách.
3. Đọc riêng loại tường bằng `revit_get_type_parameters` với `elementIds` của tường hoặc `typeIds` của loại. Truyền kết quả một loại vào `thickness`. Kiểm `typeId` và giá trị chuẩn của tham số bề dày `Width`. Nếu tên tham số được bản địa hóa, sau khi xác minh đúng tham số và đơn vị, có thể truyền bản trích gọn chỉ gồm `typeId`, `canonicalUnit`, `canonicalValue`. Hàm không thể xác nhận nguồn gốc của ba trường đã tách.

| Nguồn | Dữ liệu dùng để đối chiếu |
|---|---|
| `details` từ `revit_get_element_details` | `elementId`, `levelId`, `typeId`, tên tầng và loại nếu có. Chiều dài theo `location.length`, chiều cao bằng `boundingBox.max.z − boundingBox.min.z`. Cả hai khối phải ghi `unit="mm"`. Cần đủ tọa độ X, Y, Z của hai đầu trục (`start`, `end`) và hai góc hộp bao (`min`, `max`). |
| `parameters` từ `revit_get_element_parameters` với `includeReadOnly=true` | `found=true`, `elementId`, `typeId`. Dùng `builtInParameter` để xác định `WALL_BASE_CONSTRAINT` (ID tầng chân trong `rawValue`), `CURVE_ELEM_LENGTH` (dài), `WALL_USER_HEIGHT_PARAM` (cao tự do). Mỗi tham số xuất hiện đúng một lần. Hai kích thước phải có `canonicalUnit="mm"` và `canonicalValue` dạng số. Tên tầng lấy từ `referencedElement.name`, tên loại từ `name` của tường. |
| `thickness` từ loại tường | Chỉ dùng bề dày chuẩn theo mm của đúng loại. Tên loại, số hiển thị, kích thước hộp bao và bề dày thiết kế đều không đủ để suy ra số đo. |

Chỉ dùng cho nhóm tường (`Walls`, `Wall` hoặc `OST_Walls`). Kiểm độc lập điều kiện hình học trước khi áp dụng. Hộp bao có thể bao cả phần nhô ra. Riêng tham số cao tự do không chứng minh được biên dạng đã dựng. Tách các tường cong, nghiêng, bị cắt, gắn đỉnh/chân, ràng buộc đỉnh vào tầng hoặc có biên dạng đặc biệt để người phụ trách kiểm riêng.

## Đối chiếu trục tường và hộp giới hạn (bounding box)

Hai đầu trục phải cùng cao độ. Khoảng cách giữa hai đầu trên mặt bằng XY được lệch tối đa 0,002 mm so với `location.length`. Hộp bao phải có `min < max` trên cả ba trục. Với từng tọa độ X và Y của **cả hai đầu**, hàm cho phép vượt biên hộp tối đa 0,001 mm để tính đến sai số làm tròn. Quy tắc này áp dụng cả khi tường đặt chéo hoặc đảo đầu trục.

Trong [mẫu 1740](../examples/field/revit-1740.json), nếu đổi riêng `boundingBox.max.x` từ 4.800 mm xuống 100 mm, điểm cuối trục ở X = 4.800 mm nằm ngoài hộp. Mã `details.boundingBox.max.x.excludes_end` chỉ rõ biên và đầu trục cần kiểm lại. Kết quả có `wall_ok=False`, `qs_ready=False`, còn `gross_m2`, `gross_m3` và `qs_wall` đều là `None`.

Hàm Python `review` vẫn nhận riêng nguồn `parameters` khi không có `details`. Khi gửi cả hai, tham số đúng không bù được tọa độ thiếu hoặc mâu thuẫn trong `details`. Công cụ `revit_check_wall` từ chối đầu vào thiếu tọa độ. Với đầu vào đủ trường, xem `issues` để biết hai biên nào trùng nhau, bị đảo ngược hoặc đầu trục nào nằm ngoài hộp.

## Ví dụ mô phỏng

Các ID và kích thước sau là dữ liệu minh họa. `expected` bắt buộc có ba ID nguyên dương, chiều dài và chiều cao theo mm. Có thể thêm `level_name`, `type_name`, `thickness_mm` và `unit="mm"`. Hàm đối chiếu chính xác từng giá trị được giao.

```python
from servers.verify_revit import review
from servers import qs_wall_boq

expected = dict(element_id=101, level_id=7, type_id=42, length_mm=5000, height_mm=3000)
details = dict(
    elementId=101, category="Walls", levelId=7, typeId=42,
    location=dict(type="curve", unit="mm", length=5000,
                  start=dict(x=0, y=0, z=4200), end=dict(x=5000, y=0, z=4200)),
    boundingBox=dict(unit="mm", min=dict(x=0, y=-100, z=4200),
                     max=dict(x=5000, y=100, z=7200)))
width = dict(typeId=42, canonicalUnit="mm", canonicalValue=200)
result = review(expected, details=details, thickness=width)
assert result["wall_ok"] and result["qs_ready"]
draft = qs_wall_boq.run(dict(
    source="DEMO", revision="R01", walls=[result["qs_wall"]],
    deduction=dict(mode="none", threshold_m2=None), previous_boq=None))
assert draft["lines"][0]["gross_m3"] == "3"
```

Kết quả mẫu là 15 m² và 3 m³. `qs_wall` là **một dòng** trong `walls` của [`qs_wall_boq`](../servers/qs_wall_boq.py), với `wall_id="101"`, `count=1`, `openings=[]` và `boq=None`. Danh sách rỗng chỉ có nghĩa là chưa đưa lỗ vào phép đo. Gắn nguồn và lần sửa đã đối chiếu khi lập bảng khối lượng thực tế.

## Đọc trạng thái

| Dấu hiệu | Cách xử lý |
|---|---|
| `wall_ok=False` | Xem mã trong `issues` và số đo hợp lệ ở `readings` theo nguồn. Ví dụ `conflict.height_mm` báo hai nguồn khác nhau. `actual` giữ giá trị đầu tiên đọc được, ưu tiên `details`. Dừng chuyển QS khi còn sai khác. |
| `wall_ok=True` và `thickness.missing` | Tường khớp yêu cầu dài, cao và nhận dạng. Có thể xem `gross_m2` nhưng chưa có thể tích. Bổ sung bề dày từ đúng loại. |
| `wall_ok=True` và `qs.thickness_mm` | Chiều dày nằm ngoài giới hạn hoặc có hơn ba chữ số thập phân. Không làm tròn giá trị để vượt kiểm tra. |
| `ok=True` | Tất cả kiểm tra đạt và `qs_ready=True`. Dòng nháp dùng chiều dài và chiều cao theo mm nguyên dương, dài tối đa 1.000.000, cao tối đa 100.000, dày từ 1 đến 5.000 mm với bước 0,001 mm và không vượt dài hoặc cao. `write_allowed=False` trong mọi trường hợp. |

Chạy kiểm thử [hàm Python](../tests/test_verify_revit.py) và [công cụ MCP](../tests/test_revit_check_tool.py) từ thư mục gốc bằng `.venv/Scripts/python.exe -B -m unittest tests.test_verify_revit tests.test_revit_check_tool`. Các bài này chỉ dùng dữ liệu mô phỏng và bản trích ngoại tuyến.
