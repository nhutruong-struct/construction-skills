# Navisworks Manage 2026 · Kiểm tra mô hình tổng hợp

Dùng cho điều phối viên BIM cần xem nguồn mô hình, đối tượng đang chọn, các phép kiểm va chạm đã lưu và kết quả của từng phép kiểm. Chỉ kết nối khi người dùng nhấn nút trong Navisworks. Mỗi phiên gắn với một tài liệu. Đọc dữ liệu có sẵn không chạy lại Clash Detective.

## Cài trên Windows

1. Dùng Navisworks **Manage 2026** x64, .NET Framework 4.8 Developer Pack và .NET SDK. Phiên bản này nhắm API v23. Xem [SDK Autodesk](https://aps.autodesk.com/developer/overview/navisworks-api) và [quy cách đóng gói](https://aps.autodesk.com/marketplace/publisher-center/navisworks-publisher-guidelines). Dùng hai DLL tham chiếu của chính bản Manage đã cài. Không sao chép DLL Autodesk vào gói phát hành.
2. Chạy từ gốc repo. Nếu Manage cài ở thư mục khác, thêm đối số `"-p:NavisworksDir=D:\Autodesk\Navisworks Manage 2026"` với đường dẫn thật chứa `Autodesk.Navisworks.Api.dll` và `Autodesk.Navisworks.Clash.dll`.

```powershell
dotnet build .\native\Navisworks\ConstructionSkills.Navisworks.csproj -c Release
```

3. Khi Navisworks đã đóng và đã kiểm tra nguồn plugin, chép **cả thư mục** `native\Navisworks\bin\Release\ConstructionSkills.Navisworks.bundle` vào `%APPDATA%\Autodesk\ApplicationPlugins\`. Trong thư mục bundle phải có `PackageContents.xml` và `Contents\v23\ConstructionSkills.Navisworks.dll`. Kiểm tra phiên bản nếu đã có thư mục cùng tên. Khi gỡ, đóng Navisworks rồi chuyển riêng bundle đó ra ngoài thư mục plugin.
4. Mở một bản NWF thử nghiệm có các mô hình đã tải, vào Add-Ins → Construction Skills, ghi mã tiến trình PID. Nhấn lại để ngắt kết nối. Nếu đổi tài liệu hay thấy `RECONNECT_DOCUMENT`, tắt rồi bật lại trên đúng bản cần xem.

## Đọc dữ liệu

Dùng Python đã cài thư viện của repo. Đổi `12345` bên dưới thành PID trong thông báo vừa nhận. Lệnh cuối dành cho cấu hình máy chủ stdio của ứng dụng AI.

```powershell
python -m servers.local targets
python -m servers.hub --project demo --native navisworks:12345 --mode read_only
```

Có thể nói với AI “Liệt kê các mô hình đang ghép rồi cho tôi các phép kiểm va chạm đã lưu, kèm trạng thái và thời gian chạy. Đừng chạy lại.” Đầu tiên, AI gọi `native_status` với `{"host":"navisworks"}` để lấy `document_id` và `revision`. Gọi `navis_read` với hai mã đó cùng `query` trong bảng, rồi gọi `read_report` với `report_id`, `cursor` ban đầu bằng `null` và `limit` từ 1 đến 100.

| Giá trị của query | Kết quả |
|---|---|
| `{"action":"models"}` | GUID, tên hiển thị và đơn vị của từng mô hình |
| `{"action":"selection"}` | GUID, tên và lớp của các đối tượng đang chọn |
| `{"action":"tests"}` | GUID phép kiểm, loại, trạng thái, số mục cấp đầu, dung sai gốc và lần chạy cuối |
| `{"action":"results","test_id":"12345678-1234-1234-1234-123456789abc","limit":20}` | Thay GUID mẫu bằng một `test_id` vừa nhận. Dòng đầu là tóm tắt, sau đó tối đa `limit` kết quả riêng lẻ, kể cả kết quả trong nhóm |

Ba truy vấn đầu đọc tối đa 200 mục. `results` nhận từ 1 đến 199. Kiểm tra `truncated` trước khi kết luận về phạm vi. Phân trang báo cáo chỉ trả lại các dòng đã thu được. `top_level_items` có thể tính cả nhóm. `distance_raw` và `tolerance_raw` là số gốc API, cần đối chiếu đơn vị trong ứng dụng trước khi quy đổi. GUID đối tượng rỗng hoặc trùng phải xác minh thêm. Không dùng trực tiếp GUID này làm IFC GlobalId. Không coi kết quả lưu cũ, dở dang hoặc trống là bằng chứng không có va chạm.

## Khi cần chạy lại một phép kiểm

- Dùng riêng một bản sao NWF đang mở. Đối chiếu các liên kết, tọa độ, đơn vị, hai tập chọn, quy tắc bỏ qua và dung sai trên giao diện. Phiên bản này từ chối chạy trên tệp khác NWF, GUID rỗng hoặc khi một trong hai tập chọn không trả về phần tử.
- Trong `plan_and_approve`, gọi `navis_propose_test` với `document_id`, `revision` và `test_id`. Xem kỹ báo cáo xem trước, gồm số phần tử từng bên. Việc đổi lựa chọn hoặc sửa tài liệu có thể làm hết hiệu lực phiên bản. Khi đó lấy trạng thái mới và lập lại đề xuất.
- Gọi `plan_actions` với `target_id` bằng `document_id`, đúng `revision` và duy nhất một mã đề xuất. Người phụ trách kiểm tra và duyệt qua CLI. Sau `execute_plan` vẫn cần người dùng xác nhận trên giao diện. Add-in gọi `TestsRunTest` cho đúng một GUID. Kết quả cập nhật trong bộ nhớ. Plugin không tự lưu tệp hoặc gửi lên CDE.
- Khi xác nhận thành công, đọc lại `native_status` và `results`. Đối chiếu thời điểm chạy và trạng thái. Gặp `CHECK_RERUN_OUTCOME`, hết thời gian hoặc mất kết nối thì kiểm tra trực tiếp Clash Detective. Tuyệt đối không tự chạy lại. Phục hồi từ bản sao theo quy trình của dự án.

## Kiểm thử

Đã biên dịch với DLL API và Clash v23 có chữ ký Autodesk. Máy dùng để phát triển chưa cài Navisworks Manage để thử trực tiếp. Trước khi áp dụng hãy thử trên mô hình tổng hợp, đối chiếu giao diện với số mô hình, lựa chọn và kết quả trong nhóm. Thử đổi lựa chọn sau khi lập kế hoạch, từ chối xác nhận, rồi thử duyệt lại từ đầu trên bản sao và kiểm tra một phép kiểm duy nhất được chạy lại.
