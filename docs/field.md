# Kết quả thử nghiệm cầu nối và các bản sửa lỗi trong v0.6.1

## Năm lỗi được kiểm lại trong 0.6.1

Các ca dưới đây chạy ngoại tuyến qua Hub, sử dụng bản trích đã lưu và dữ liệu biến đổi có chủ đích. Lần chạy trên ứng dụng Autodesk thuộc đợt 0.6.0. Chọn [kết quả từng ca](../index.html#release061) để tải đầu vào và kết quả JSON.

| Phần kiểm | Tình huống từng gây lỗi | Kết quả cần đạt |
|---|---|---|
| Revit sang QS | Tường dài 4.800 mm theo trục X nhưng hộp bao chỉ đến X = 100 mm | Báo mâu thuẫn và dừng chuyển QS. Không coi khối lượng bị chặn là số 0 |
| AutoCADBridge | Đối tượng LINE có thêm `color_index` và `extents` | Đọc cả dạng gốc tám trường và dạng rút gọn sáu trường. Tiếp tục từ chối khóa lạ |
| Dung sai CAD | 8.192,87 − 3.392,37 = 4.800,50 mm | Chấp nhận đúng ngưỡng +0,5 mm, từ chối kích thước ngoài khoảng cho phép |
| Navisworks | GUID của nhãn viết hoa, GUID trong báo cáo viết thường | Ghép đúng cùng một mã. Vẫn chặn nhãn trùng và giữ nguyên phân biệt hoa thường của IFC GlobalId |
| Chọn công cụ | “Kiểm tra tham số tường từ bản trích Revit” | Dùng `revit_review_parameters` và `read_report`. Khi cần đo kích thước tường thì dùng `revit_check_wall` |

Chạy `python -m examples.field.regressions` để kiểm cả năm ca. Trong tab AutoCAD của trang, mở **Kiểm tra bản trích và kết quả JSON** để chọn dạng LINE. Chỉ chuyển mảng `entities` vào trường tương ứng của công cụ sau khi xác minh phiên, đơn vị và tính đầy đủ. Mỗi tệp tải xuống từ mục bản trích đã có các trường ngữ cảnh cần thiết.

## Thử nghiệm trên máy ngày 18/12/2026

[Trở lại kết quả và ảnh chụp](../index.html#field). Hai bản vẽ và mô hình dùng riêng để kiểm thử. Mã nguồn dùng các cầu nối sẵn có. Trang mở ngoại tuyến chỉ đọc dữ liệu đã đóng gói, không kết nối Autodesk hoặc thu thập thông tin máy.

## AutoCADBridge · 2024 và 2025

Gateway cũ còn trong phiên AI báo 2.1.2. Thử nghiệm dùng hai tiến trình MCP stdio riêng khởi động từ bản dwg-mcp 2.6.0 đã cài. Không thay đổi cấu hình. Với từng năm, INT đối chiếu phiên bản phát ra từ initialize, danh mục 84 công cụ, health, mã băm tệp gateway và plugin theo manifest gói cài. Đây là kiểm tra nhất quán tại máy.

1. Kiểm PID, giờ mở, mã phiên và mã tài liệu với biên nhận của bản thử lần trước. Chọn đúng đích bằng `dwg_switch_target`. Đọc `dwg_get_drawing_info`, xác nhận Model và Millimeters.
2. Kiểm lại đường thẳng dài 3.000 mm và đường tròn bán kính 300 mm. Chỉ tiếp tục khi bản vẽ có đúng hai đối tượng thử này và chưa có layer CS06_TEST.
3. Tạo layer màu ACI 4 và bốn LINE. Các đỉnh tính bằng mm là (−900, −1050), (3900, −1050), (3900, 1950), (−900, 1950). Đọc lại theo handle sau từng bước và đối chiếu qua `dwg_get_entity_properties`. Chụp trực tiếp bằng `dwg_capture_view_image`.
4. Hai bản vẽ đều có thêm bốn cạnh, giữ hai đối tượng cũ, tổng cộng sáu đối tượng trong Model. Chu vi 15.600 mm và diện tích 14,4 m². Bản vẽ chưa lưu. Chỉ dùng hình học để đo, không suy kích thước từ ảnh. Mục thử vẽ đường thẳng và đường tròn trên trang ghi lại đợt trước.

Công cụ `cad_check_rectangle` kiểm bốn LINE trên cùng layer, song song các trục và thuộc mặt phẳng Z=0. Đầu mút phải thực sự khép kín. Dung sai 0,5 mm áp dụng cho kích thước thiết kế. [Cách trích bốn cạnh](verify-cad.md).

## RevitBridge · Revit 2024.3

Phiên thử CS-Bridge-Test dùng rvt-mcp 2.5.2. Trước khi ghi tạm, INT đối chiếu PID và giờ mở, ID tài liệu, đường dẫn mẫu riêng, trạng thái chưa sửa, Level 1 và mặt bằng 356. Không mở hoặc chuyển tài liệu.

Một lần gọi `revit_send_code_to_revit` thực hiện giao dịch thử có hoàn tác sau khi biên dịch kiểm tra. Trong giao dịch, hai tường thẳng không có lỗ mở được tạo rồi tái sinh mô hình. Dữ liệu phần tử và tham số do hai bộ xử lý gốc GetElementDetails và GetElementParameters của bridge trả về trước khi hoàn tác. Chiều dày đối chiếu riêng qua `revit_get_type_parameters`.

| ID tạm | Type | Chiều dày chuẩn | Thể tích thô |
|---|---|---|---|
| 301587 | 1738 | 138,5 mm | 1,9944 m³ |
| 301588 | 1740 | 200 mm | 2,88 m³ |

Cả hai dài 4.800 mm, cao 3.000 mm. Type 1738 có tên ghi 138 mm, Revit hiển thị 139 mm. Công cụ nhận giá trị 138,5 mm từ Width.canonicalValue với đơn vị mm. Hai dòng đi qua `revit_check_wall` và `qs_wall_boq` giữ đủ độ chính xác, chưa gán mã và không cộng vào tổng BOQ.

Biên nhận chung của mã động ghi `outcome=unknown`. Bằng chứng hoàn tác gồm trạng thái giao dịch RolledBack, hai ID tạm không còn, số tường từ 0 lên 2 rồi về 0. Gọi lại `revit_ai_element_filter` sau giao dịch trả 0 tường, `revit_get_document_state` báo tài liệu chưa sửa và mặt bằng vẫn là 356. Không dùng lại ID tạm để thao tác. Không chạy lại mã ghi để suy đoán kết quả.

[Hướng dẫn đo tường](verify-revit.md) mô tả bản trích hình học, chiều dày độc lập và giới hạn. Không khái quát các phép đo thô sang tường nghiêng, cong, có biên dạng phức tạp hoặc lỗ mở.

## Navisworks Manage 2026 · Chờ thử trên ứng dụng

Không tìm thấy Roamer.exe, bản cài Manage hay phiên Navisworks được ghim trên máy thử. Hai thư viện Autodesk.Navisworks.Api và Autodesk.Navisworks.Clash có chữ ký Autodesk hợp lệ, phiên bản 23.0.0.0. Biên dịch lại add-in .NET Framework 4.8 thành công, không có cảnh báo hoặc lỗi. Chưa xác minh tải plugin trong ứng dụng.

Dữ liệu mô phỏng gồm bốn kết quả chia hai trang. Sau khi loại một cặp trùng và một cặp đạt ngưỡng, còn một va chạm cứng và một vi phạm khoảng hở. Hai chủ đề BCF 2.1 đã được mở lại ở trạng thái Open. Không có ứng viên đóng. Không chạy Clash Detective, không ghi CDE.

Khi có máy Manage, dùng [cách ghim phiên](../native/Navisworks/README.md), chọn bản NWF thử và kiểm lần chạy đã lưu. Đọc `navis_read` với query results, lấy từng trang qua `read_report`. Xác minh đơn vị, dấu khoảng cách, bảng tầng và hệ trước khi dùng `navis_check_saved_clashes`. [Kiểm tra dữ liệu nguồn](verify-navis.md).

## Chạy lại bằng dữ liệu đã công khai

Từ thư mục gốc sau khi cài thư viện, chạy hai lệnh sau. Phép thử chỉ dùng dữ liệu trong examples/field. Không cần mở ứng dụng để tính lại.

```powershell
python -m examples.field.replay
python -m unittest tests.test_field tests.test_verify_cad tests.test_verify_revit tests.test_verify_navis
```

Trong trang kết quả, chọn một bản trích để xem cả đầu vào và kết quả. Tệp JSON tải xuống chỉ chứa đầu vào của lệnh tương ứng. Dùng tên công cụ và đối tượng JSON đó với Hub ở chế độ chỉ đọc. Các mã nguồn CS06 và TEST-01 là nhãn kiểm thử, không phải số phiên bản dự án.
