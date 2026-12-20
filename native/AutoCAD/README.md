# Kết nối một bản vẽ AutoCAD qua Hub

Nếu dùng **AutoCADBridge** với `dwg-mcp`, xem [hướng dẫn trực tiếp cho AutoCAD 2024 và 2025](../../docs/phase2.md#autocadbridge-trên-autocad-2024-và-2025). Bộ cài dwg-mcp 2.6.0 có sẵn cả hai năm. Không chạy script bổ sung `Add-DwgBridge2025.ps1` của bản phát triển 2.1.2 khi dùng 2.6.0. Các bước dưới đây dành riêng cho add-in của Hub.

Dùng AutoCAD đầy đủ trên Windows x64. Chọn **một** bản dựng khớp phiên bản cài trên máy. Bản 2024 dùng .NET Framework 4.8. Bản 2025 này nhắm .NET 8. Với 2025 Update 1.4 trở lên, kiểm tra lại runtime trước khi dùng theo [bảng tương thích của Autodesk](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Customization/files/GUID-A6C680F2-DE2E-418A-A182-E4884073338A.htm). Hai gói đã biên dịch trên máy có API tương ứng. Việc nạp và sửa DWG trong AutoCAD cần kiểm thử tại máy triển khai.

## Cài đặt và chọn bản vẽ

1. Dùng .NET SDK 8 trở lên và thư viện của AutoCAD đã cài. Bản 2024 cần thêm .NET Framework 4.8 Developer Pack. Chạy một lệnh phù hợp từ gốc repository. Nếu cài ở vị trí khác, thêm đối số `"-p:AcadDir=D:\Autodesk\AutoCAD 2025"` đã sửa theo đường dẫn thực.
2. Chép đúng thư mục `.bundle` từ `native/AutoCAD/bin/Release/` vào thư mục ApplicationPlugins được quản trị viên cho phép, ví dụ `%APPDATA%\Autodesk\ApplicationPlugins`. Giữ nguyên cấu trúc chứa `PackageContents.xml` và `Contents`. Không hạ SECURELOAD. Xem [cơ chế nạp gói Autodesk](https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Customization/files/GUID-E69C877D-F84B-4282-807D-E084C931D533.htm).
3. Mở một bản sao DWG dùng để thử. Nhập `CSBRIDGE` trong bản vẽ cần kết nối, để AutoCAD ở trạng thái chờ lệnh. Chọn đúng PID ở Hub. Việc chuyển tab sang bản vẽ khác làm yêu cầu bị từ chối. Nhập `CSBRIDGEOFF` để ngắt trước khi chọn bản vẽ khác. Đóng bản vẽ đã chọn cũng ngắt phiên.

```powershell
dotnet build native/AutoCAD -c Release -p:AcadYear=2025
dotnet build native/AutoCAD -c Release -p:AcadYear=2024
```

## Thử lần đầu

Nhờ AI đọc tên bản vẽ, đơn vị và tối đa 20 layer. So với bản vẽ trước khi đề xuất tạo một layer thử. Dùng `native_status` để lấy `document_id` và `revision` trước khi gọi `cad_read` hoặc `native_propose`. Bảng dưới liệt kê đối số của từng thao tác. Khi gửi qua Hub, thêm tên thao tác vào trường `action`. Ví dụ, giá trị của `query` là `{"action":"layers","limit":20}` hoặc giá trị của `change` là `{"action":"layer","name":"CS_TEST","color":3}`.

| Thao tác | Dữ liệu mẫu | Kết quả và giới hạn |
|---|---|---|
| `drawing` | `{}` | Tên tệp, đơn vị INSUNITS, tab Model, trạng thái chỉ đọc và layer hiện hành |
| `layers` | `{"limit":20}` | Mã handle, tên, màu ACI, khóa, tắt, đóng băng và nguồn tham chiếu |
| `entities` | `{"layer":"*","limit":20}` | Chỉ các đối tượng cấp trên cùng trong Model Space. Thay dấu sao bằng tên layer để lọc. Đường thẳng có tọa độ WCS |
| `layer` | `{"name":"CS_TEST","color":3}` | Đề xuất một layer mới với chỉ số màu ACI từ 1 đến 255 |
| `line` | `{"layer":"CS_TEST","x1":0,"y1":0,"x2":100,"y2":0}` | Đề xuất một đoạn thẳng trên mặt phẳng WCS Z = 0. Tọa độ dùng đơn vị bản vẽ, chỉ thực hiện trên tab Model khi đã khai báo đơn vị |

Giới hạn đọc từ 1 đến 199 mục và một dòng tóm tắt. Nếu `truncated=true`, kết quả là một phần. Thu hẹp theo layer, không dùng số đã trả để kết luận tổng khối lượng. Bỏ qua nội dung lồng trong block và Xref. Tên trên 80 ký tự được rút gọn khi hiển thị.

Hai thao tác tạo mới cần lập đề xuất, duyệt và xác nhận ngay trong AutoCAD. Kiểm tra tên tệp, đơn vị, tọa độ, layer và màu. Lệnh tạo đường thẳng cần layer đã tồn tại, hiển thị, không khóa và không thuộc Xref. Sau mỗi lần ghi, đọc lại bằng phiên bản mới và kiểm tra handle trước khi tiếp tục. Add-in dùng [khóa tài liệu](https://help.autodesk.com/cloudhelp/2026/ENU/OARX-DevGuide-Managed/files/GUID-A2CD7540-69C5-4085-BCE8-2A8ACE16BFDD.htm) cùng transaction. Mọi thay đổi chỉ nằm trong bản vẽ đang mở cho tới khi bạn tự lưu. Nếu mất kết nối sau xác nhận, đối chiếu bản vẽ trước khi lập đề xuất khác để tránh tạo trùng.
