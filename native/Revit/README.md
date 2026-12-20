# Kết nối Revit 2024 trên Windows

Đã biên dịch cho Revit 2024 x64 và .NET Framework 4.8. Cần kiểm thử trên dự án mẫu trước khi triển khai vào dự án thật. Không dùng DLL này cho năm Revit khác.

## Nạp add-in

1. Cài .NET SDK và .NET Framework 4.8 Developer Pack trên máy dựng. Trong thư mục gốc, chạy `dotnet build native/Revit/ConstructionSkills.Revit.csproj -c Release`. Nếu Revit nằm ở nơi khác, thêm đối số `"-p:RevitDir=D:\Autodesk\Revit 2024"` với đường dẫn thực tế.
2. Sau khi kiểm mã và đóng Revit, sao chép `native/Revit/ConstructionSkills.addin` và `native/Revit/bin/Release/net48/ConstructionSkills.Revit.dll` vào cùng thư mục `%APPDATA%\Autodesk\Revit\Addins\2024`. Không ghi đè bản đang dùng. Giữ nguyên cấu hình bảo mật của Revit.
3. Mở lại Revit và một dự án thử. Trên thẻ **Add-Ins**, nhóm **Construction Skills**, bấm **Connect Skills**. Bấm **Disconnect Skills** để ngắt. Muốn gỡ, đóng Revit rồi lấy đúng hai tệp đã chép ra khỏi thư mục Addins.
4. Chỉ định PID của phiên này khi chạy Hub. Gọi `native_status` với `host` là `revit`. Dùng `document_id` và `revision` trả về cho `revit_read`, sau đó đọc `report_id` bằng `read_report`. Kiểm tra đúng view đang mở trước khi tiếp tục.

## Đọc mô hình

Các ví dụ dưới đây là giá trị của trường `query` khi gọi `revit_read`. ID minh họa phải thay bằng ID của phiên hiện tại. ID dương từ 1 đến 2147483647 được nhận làm đầu vào.

| Mục đích | query |
|---|---|
| Xác nhận view, tầng, tỷ lệ và trạng thái tài liệu | `{"action":"view"}` |
| Liệt kê đối tượng đã chọn bằng tay | `{"action":"selection"}` |
| Lấy ID các Level và cao độ theo gốc dự án | `{"action":"category","category":"OST_Levels","limit":30}` |
| Tìm kiểu tường có kind là Basic | `{"action":"types","category":"OST_Walls","limit":30}` |
| Tìm loại khung tên | `{"action":"types","category":"OST_TitleBlocks","limit":30}` |
| Xem GUID tham số chia sẻ kiểu Text | `{"action":"shared","element_id":135}` |
| Xem trạng thái liên kết, gốc mm và ba vector cơ sở của phép biến đổi | `{"action":"links"}` |

Tên và giá trị dài có thể bị rút gọn khi tra cứu. Nếu có dòng `truncated`, kết quả chưa đầy đủ. Giới hạn đọc là 199 mục mỗi lần. Chọn trực tiếp một nhóm nhỏ để kiểm chi tiết. Chưa tự nạp lại liên kết hoặc điều chỉnh tọa độ.

## Đề xuất trên bản sao thử

Mỗi lần gọi `native_propose` chỉ đưa **một** thao tác vào trường `change`. Đọc phần xem trước, duyệt kế hoạch đúng phiên qua CLI rồi xác nhận trực tiếp trong Revit. Xem trước chỉ kiểm điều kiện ban đầu. Kết quả hình học và vị trí thực tế được kiểm trong giao dịch sau khi chấp thuận.

- **Tường thẳng** — `{"action":"wall","level_id":101,"type_id":202,"x1_mm":0,"y1_mm":0,"x2_mm":3000,"y2_mm":0,"height_mm":2800}`. Tọa độ XY nội bộ Revit, chân tại Level, không lệch cao độ, tường Basic phi kết cấu trên workset hiện hành, tắt tự nối hai đầu.
- **Giá trị tham số** — `{"action":"parameter","element_id":135,"guid":"00000000-0000-0000-0000-000000000001","value":"Khu A"}`. Chỉ sửa Text chia sẻ trên một instance. Dùng GUID vừa tra. Không thay Type hoặc tạo binding. Không xóa giá trị. Cả nội dung cũ và mới tối đa 120 ký tự.
- **Tờ mới và một viewport** — `{"action":"sheet","number":"A-101","title":"Mặt bằng","titleblock_id":303,"view_id":404,"x_mm":420,"y_mm":297}`. Tâm khung nhìn theo hệ tọa độ tờ giấy. Dùng view chưa đặt. Kiểm tra mép tờ và nhãn trong giao dịch. Người kiểm vẫn cần rà nội dung, vùng in và phần khung tên.
- **Xuất một view** — `{"action":"export","view_id":404,"format":"pdf"}`. Hỗ trợ `pdf`, `dwg` và `ifc` theo cấu hình mặc định của API, tùy bộ xuất đã cài. Với IFC, chọn view 3D trực giao để lọc phần tử. Tìm kết quả theo mã `receipt` tại `%LOCALAPPDATA%\ConstructionSkills\Exports\<receipt>`. Đối chiếu SHA-256, mở tệp và kiểm tra phạm vi. Tệp đã ghi vẫn có thể tồn tại nếu xuất lỗi hoặc hoàn tác mô hình.

## Khi phiên thay đổi

Kết nối chỉ dùng được với đúng tài liệu lúc bấm **Connect Skills**. Nếu chuyển sang RVT khác hoặc mở lại tệp, ngắt kết nối rồi kết nối lại trên tài liệu cần dùng. Revit có thể phát hiện manifest mới ngay trong phiên đang mở. Cài khi các phiên cùng năm đã đóng để tránh ngắt thử nghiệm hoặc bật hộp thoại không mong muốn.

Add-in chuyển yêu cầu về luồng giao diện bằng [ExternalEvent của Revit](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Advanced_Topics/Revit_API_Revit_API_Developers_Guide_Advanced_Topics_External_Events_html.html). Thay view, vùng chọn, workset hiện hành hoặc sửa mô hình có thể làm hết hiệu lực phiên bản đã duyệt. Lấy trạng thái mới và lập lại đề xuất. Nếu mất phản hồi khi ghi, đối chiếu mô hình và thư mục xuất trước khi quyết định xử lý tiếp. Add-in không tự lưu RVT, đồng bộ central hay Undo. Trên bản sao thử chưa đồng bộ, người phụ trách có thể kiểm tra lịch sử và dùng Undo cho đúng giao dịch Construction Skills khi phù hợp.
