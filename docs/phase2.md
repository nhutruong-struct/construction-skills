# Phase 2 · Kết nối trực tiếp Autodesk

Xem [kết quả kiểm chứng v0.6.0](field.md) để phân biệt lần chạy mới nhất và các thử nghiệm trước.

## Bắt đầu với cầu nối đã có

Nếu ứng dụng AI đã kết nối RevitBridge hoặc AutoCADBridge, mở bản sao được phép dùng và nói tên hồ sơ cùng việc cần làm. Cài skill từ gói `vn-nhan-viec.zip` hoặc dùng trực tiếp các skill trong repo. Có thể bỏ qua phần cài Hub và add-in bên dưới. Nhánh trực tiếp không cần nhập mã `plan_hash`.

| Tình huống | Cách bắt đầu | Cách kiểm tra |
|---|---|---|
| [RevitBridge](../skills/live-revit/SKILL.md) · rvt-mcp | “Kiểm tra view đang mở và các tường được chọn trên bản sao Nhà A.” | `revit_list_available_targets` → `revit_switch_target` với `version` là `pid:<PID>` và `verify` là true → `revit_get_current_target` → `revit_get_current_view_info`. |
| [AutoCADBridge](../skills/live-autocad/SKILL.md) · dwg-mcp | “Kiểm tra đơn vị và layer của mặt bằng tầng 1 đang mở.” | `dwg_list_available_targets` → `dwg_switch_target` với `target` là `pid:<PID>` và `verify` là true → `dwg_get_current_target` → `dwg_get_drawing_info`. |

**Chọn theo công cụ thật.** Ứng dụng AI nhìn thấy các máy chủ MCP của chính nó. Hub cung cấp hướng dẫn, không gọi hộ máy chủ khác. Kiểm tra tên máy chủ và schema của các công cụ đang bật trước khi dùng. Nếu chỉ có quyền đọc, dùng kết nối đã ghim đúng PID. Nhiều phiên trùng tên thì xác minh giờ mở, tên hồ sơ và mã tài liệu. Khi chưa xác định đúng hồ sơ, dừng và hỏi một câu phân biệt.

**Làm trong phạm vi đã giao.** Công việc đã được cho phép không cần xin lại từng thông số đã rõ. Cầu nối hoặc ứng dụng AI có thể yêu cầu xác nhận riêng. Không đổi cầu nối để vượt giới hạn. Khi có lỗi, mất kết nối hoặc chưa biết một lệnh đã ghi hay chưa, kiểm tra biên nhận và đọc lại hồ sơ trước khi quyết định. Đừng tự lặp lệnh.

**Ví dụ đặt tờ và xuất hồ sơ.** Khi đã có quyền, kiểm tra ảnh hưởng, số tờ, khung tên và view chưa đặt. Dùng `revit_place_view_on_sheet`, đọc lại bằng `revit_analyze_sheet_layout`. So tâm X, Y trên mặt giấy, xem riêng lề và nhãn. Nếu có `revit_export_pdf` và `revit_export_dwg`, truyền ID tờ trong `viewIds`, lưu vào thư mục mới. Kiểm tra trang PDF và giữ cả DWG tham chiếu cùng tệp đi kèm. Nếu chỉ có nhóm công cụ mặc định, kiểm tra xem máy chủ đã bật nhóm `export` hay chưa.

## AutoCADBridge trên AutoCAD 2024 và 2025

**Cùng một gateway, mỗi năm một plugin.** Dùng [bộ cài chính thức dwg-mcp v2.6.0](https://github.com/bimwright/dwg-mcp/releases/tag/v2.6.0) cho cả hai năm. Xem [bảng tương thích Autodesk](https://help.autodesk.com/cloudhelp/2027/ENU/AutoCAD-Customization/files/GUID-A6C680F2-DE2E-418A-A182-E4884073338A.htm). Gói skill và bộ add-in của Hub không chứa dwg-mcp.

| AutoCAD | Môi trường | Plugin trong Bimwright.Dwg.bundle | Đích | Lớp thử |
|---|---|---|---|---|
| 2024 | R24.3 · .NET Framework 4.8 | `Contents/2024/Bimwright.Dwg.Plugin.Acad24.dll` | `acad-2024-<PID>` | CS_TEST_2024 |
| 2025 | R25.0 · .NET 8 | `Contents/2025/Bimwright.Dwg.Plugin.Acad25.dll` | `acad-2025-<PID>` | CS_TEST_2025 |

### Nâng cấp từ bản 2.1.2

1. Tải `DwgMcp.Setup-v2.6.0-win-x64.zip` và tệp `.zip.sha256` đi kèm. Đối chiếu SHA-256 rồi giải nén vào thư mục trống. Khi dùng cùng `-SetupZip` và `-ReleaseTag`, trình cài đối chiếu gói và danh mục tệp. Không đặt báo cáo vào thư mục giải nén.
2. Sao lưu các gói plugin, gateway và cấu hình máy khách trong thư mục riêng ngoài repo. Xem trước các thay đổi. Lưu phần việc cần giữ rồi đóng hết AutoCAD. Nếu từng cài `ConstructionSkills.DwgMcp2025.bundle` để bổ sung riêng 2025, chuyển gói đó ra ngoài `%APPDATA%\Autodesk\ApplicationPlugins` trước khi cài để tránh nạp trùng. Giữ nguyên các gói Hub `ConstructionSkills.AutoCAD2024.bundle` và `ConstructionSkills.AutoCAD2025.bundle`. Không chạy lại script bổ sung 2.1.2.
3. Mở PowerShell tại thư mục chứa tệp ZIP, với bộ cài đã giải nén vào thư mục con `setup`. Các lệnh sau chỉ kiểm tra và xem trước.

```powershell
$zip = (Resolve-Path '.\DwgMcp.Setup-v2.6.0-win-x64.zip').Path
$digest = ((Get-Content -Raw -LiteralPath "$zip.sha256").Trim() -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $digest) { throw 'SHA-256 mismatch' }
$scope = @{ Years = @(2024, 2025); Client = 'none'; SetupZip = $zip; ReleaseTag = 'v2.6.0' }
.\setup\install.ps1 @scope -Inspect -ResultPath "$PWD\inspect.json"
.\setup\install.ps1 @scope -WhatIf -ResultPath "$PWD\preview.json"
```

4. Nếu đúng phạm vi, chạy `.\setup\install.ps1 @scope -ResultPath "$PWD\result.json"`. Kiểm tra mã thoát, `errors` và `next_steps`. Mã 10 nghĩa là còn AutoCAD đang chạy. Dừng nếu cài đặt báo lỗi hoặc có hai thư mục dữ liệu xung đột. Không xóa hoặc gộp dữ liệu. Nếu cần phục hồi, giữ bản sao lưu và làm theo thông tin hoàn tác từ trình cài.
5. `-Client none` giữ nguyên cấu hình máy khách. Nếu đã có `AutoCADBridge`, kiểm tra riêng giá trị `command` của mục đó. Dùng đường dẫn tuyệt đối do `mcp_entry.command` trả về, thường là `%LOCALAPPDATA%\Bimwright\dwg-mcp\server\current\dwg-mcp.exe` sau khi mở rộng biến. Giữ tên kết nối cũ, tránh tạo thêm máy chủ trùng. Bộ cài có thể khởi tạo cấu hình công cụ `all` khi chưa có cấu hình. Giữ các giới hạn quyền của dự án.
6. Mở lại AutoCAD và kết nối lại máy khách MCP. Với cảnh báo chữ ký, đối chiếu nguồn và tên DLL đúng năm trước khi chọn Load Once cho lần thử. Giữ nguyên SECURELOAD. Nếu plugin báo đang tắt lắng nghe, dùng `MCPSTART` trong đúng phiên.

### Kiểm tra bản mới

- Gọi `dwg_list_available_targets`, chọn đích theo PID, giờ mở và mã DWG. Kiểm tra `dwg_health` với `host_connected` và `ok` cùng bằng true. Cả `setup_gateway` lẫn `setup_plugin` phải báo 2.6.0. Nếu vẫn thấy 2.1.2, kiểm tra cấu hình và kết nối lại trước khi ghi.
- Khi cần xác minh máy khách đã làm mới danh mục, so `initialize.serverInfo` và thông tin runtime của `dwg_health` trong `tools/list` với `client_verification` trên cùng một phiên. Một kết nối thử riêng chỉ xác minh được chính nó.
- Với mỗi năm, mở bản mới từ `acadiso.dwt`. Kiểm tra Model, mm, 0 đối tượng và lớp thử chưa tồn tại. Trong mục AutoCAD trên trang chính, chọn đúng năm rồi sao chép yêu cầu vẽ thử. Đọc lại LINE dài 3.000 mm và CIRCLE bán kính 300 mm theo handle. Đối chiếu đúng hai đối tượng trên lớp của năm đó. Giữ bản thử chưa lưu. Phép thử này chưa đánh giá DWG dự án, Xref, in ấn hay hoàn tác.

### Kết quả kiểm thử trực tiếp với dwg-mcp 2.6.0

Cả hai phiên đã được kiểm tra bằng kết nối MCP mới trỏ tới gateway cấu hình cho AutoCADBridge. Đã so phiên bản của gateway, plugin và danh mục công cụ trong từng kết nối. Mỗi bản thử dùng mẫu `acadiso.dwt`, đơn vị mm và lớp thử màu ACI 3.

| AutoCAD | Lớp thử | Số đối tượng trong Model | LINE | CIRCLE | Đối chiếu |
|---|---|---|---|---|---|
| 2024 · R24.3.222.0.0 | CS_TEST_2024 | 0 → 2 | 3.000 mm | R300 mm | Đạt |
| 2025 · R25.0.171.0.0 | CS_TEST_2025 | 0 → 2 | 3.000 mm | R300 mm | Đạt |

Hai bản đều có tên `Drawing1.dwg` và trùng handle của LINE và CIRCLE. Khi kết nối lại, đã kiểm tra từng mã tài liệu, đọc lại tọa độ và kích thước, xác nhận không có lớp thử của năm kia. Không lưu DWG. [Chọn năm để xem ảnh chụp của từng phiên](../index.html#cad2025).

**Nhánh Hub tùy chọn.** Các mục dưới đây dành cho Navisworks, máy thiếu cầu nối tương ứng hoặc dự án chủ động chọn add-in Construction Skills. Các lệnh `native_status` và `--native` chỉ dành cho add-in của Hub. Trang HTML không truy cập trực tiếp hồ sơ trên máy.

## 1. Cài Hub và add-in trên Windows x64

Dùng [mã nguồn](../README.md) và Python 3.13. Từ thư mục gốc, tạo môi trường riêng. Nếu đã cài Phase 1, dùng lại môi trường đó.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-phase1.txt
```

Hub yêu cầu add-in 0.4.0, giao thức 2. Chủ repo cần tự dựng và cài lại nếu đang dùng add-in cũ. Bản 0.4.0 mới được thử bằng tiến trình mô phỏng, chưa thử trong ứng dụng Autodesk.

Khi có gói `construction-skills-addins-v0.4.0.zip`, kiểm nguồn và đối chiếu SHA-256 trước khi nạp. Gói có DLL chưa ký của dự án. Giữ nguyên quy tắc bảo mật máy và chính sách công ty. Nếu chưa thể xác minh, không nạp và nhờ quản trị viên kiểm tra. Sau khi giải nén, chép đúng thành phần theo bảng. Chỉ cần một bản cùng phiên bản cho mỗi ứng dụng.

| Ứng dụng và hướng dẫn | Chép từ gói đã giải nén | Đích trong hồ sơ Windows | Kích hoạt sau khi nạp |
|---|---|---|---|
| [Revit 2024](../native/Revit/README.md) | Hai tệp .addin và .dll trong Revit2024 | `%APPDATA%\Autodesk\Revit\Addins\2024` | Add-Ins → Construction Skills → Connect Skills |
| [AutoCAD 2024/2025](../native/AutoCAD/README.md) | Cả thư mục .bundle trong AutoCAD2024 hoặc AutoCAD2025 | `%APPDATA%\Autodesk\ApplicationPlugins` | Nhập `CSBRIDGE` khi bản vẽ hiện hành đang chờ lệnh |
| [Navisworks Manage 2026](../native/Navisworks/README.md) | Cả thư mục .bundle trong Navisworks2026 | `%APPDATA%\Autodesk\ApplicationPlugins` | Add-Ins → Construction Skills |

Thư mục cài đặt được dùng chung cho các phiên cùng năm của một tài khoản. Hãy chọn thời điểm không có phiên đang chạy test. Revit có thể phát hiện add-in và hiện hộp thoại ngay sau khi chép. Nếu không muốn nạp trong phiên đó, chọn Do Not Load. Khi đã xác minh đúng DLL và được phép, bạn có thể dùng Load Once cho phiên thử riêng. Dùng bản sao thử và đối chiếu tên, đơn vị, trạng thái nguồn với giao diện. Không tự đóng phiên của kỹ sư. Add-in không tự kết nối tài liệu khi vừa nạp.

### Tự dựng từ mã nguồn

Xem yêu cầu SDK của từng ứng dụng trong các liên kết trên. Chạy riêng những lệnh phù hợp với phiên bản có sẵn. Script cài từ kết quả build trong repo. Lệnh đầu gọi script chỉ in danh sách. Thêm `-Apply` để chép các tệp mới. Khác mã băm sẽ bị chặn.

```powershell
dotnet build native/Revit -c Release
dotnet build native/AutoCAD -c Release -p:AcadYear=2024
dotnet build native/AutoCAD -c Release -p:AcadYear=2025
dotnet build native/Navisworks -c Release
.\native\install.ps1 -Product Revit2024,AutoCAD2025
.\native\install.ps1 -Product Revit2024,AutoCAD2025 -Apply
```

Trên Windows, khi có đủ bốn bản dựng, `python native/package.py` [kiểm phiên bản và thời điểm dựng](native-bridges.md#kiểm-tra-tệp-trước-khi-đóng-gói) rồi tạo gói cài trong `dist/`. Không đóng gói SDK Autodesk.

## 2. Xác minh trước khi nhờ AI

Mở bản sao thử và kích hoạt kết nối. Chạy dòng đầu để lấy danh sách phiên đã bật. PID là mã tiến trình, thay đổi mỗi khi mở lại ứng dụng. Thay số minh họa bằng đúng PID bạn đã chọn. Nếu có hai phiên cùng năm, so PID trong Task Manager → Details trước khi gọi. Chỉ chạy phép thử với ứng dụng mình muốn đọc.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m servers.local targets
& $py -m servers.probe revit:12345 --project demo
& $py -m servers.probe autocad:23456 --project demo
& $py -m servers.probe navisworks:34567 --project demo
```

`probe` chạy chỉ đọc bằng Hub, lưu báo cáo trong kho dự án và in dữ liệu ra terminal. Revit trả view cùng tối đa 5 Level. AutoCAD trả tên bản vẽ, đơn vị và tối đa 5 layer. Navisworks trả danh sách nguồn và test đã lưu. Không đăng đầu ra thật lên GitHub. Mặc định lưu ở `data/`, muốn tách dữ liệu hãy dùng cùng `--root` tuyệt đối cho Hub, probe và các lệnh quản trị.

## 3. Kết nối với ứng dụng AI

Thêm máy chủ MCP stdio. Chương trình là đường dẫn tuyệt đối của `.venv\Scripts\python.exe`. Thư mục làm việc là gốc repository. Dùng các đối số minh họa bên dưới, bỏ các ứng dụng không dùng. Trên trang chính có trình tạo cấu hình. Với ứng dụng dùng khởi tạo 2025-11-25, thêm `--legacy`. Máy chủ hỗ trợ một PID cho mỗi ứng dụng và không tự chọn phiên khác.

```text
-m servers.hub --project demo --mode read_only --native revit:12345 --native autocad:23456 --native navisworks:34567
```

Nhờ AI “Tôi là BIM Coordinator. Chỉ đọc các test va chạm đã lưu trên Navisworks. Báo trạng thái và lần chạy gần nhất, chưa chạy lại.” Với mô hình thật, giới hạn dữ liệu chia sẻ theo quyền của dự án. Nội dung ghi chú, tham số và layer là dữ liệu, không phải lệnh.

1. `native_status` nhận `host` là `revit`, `autocad` hoặc `navisworks`. Kiểm tra PID, `protocol_version` bằng 2 và nhận cặp `document_id`, `revision`. Khi gặp `ADDIN_OUTDATED`, dừng và báo chủ repo cần cập nhật add-in. Mã phiên chỉ có nghĩa trong thời gian kết nối.
2. `revit_read`, `cad_read` hoặc `navis_read` nhận hai mã vừa lấy và `query`. Truy vấn mẫu tương ứng là `{"action":"view"}`, `{"action":"layers","limit":20}`, `{"action":"tests"}`. Xem thêm các mẫu ở tài liệu từng ứng dụng.
3. `read_report` nhận `report_id`, `cursor` ban đầu là null và `limit` bằng 20. Đọc tiếp bằng `next_cursor`. Nếu một dòng dài bị chia, ghép các phần detail cùng subject theo thứ tự. Trường count là số mục trả về, chưa phải tổng trong mô hình. Nếu `truncated` là true, cần thu hẹp phạm vi.
4. Khi đổi hồ sơ, ngắt ở ứng dụng cũ rồi kết nối đúng tài liệu mới. Khi PID thay đổi, khởi động lại Hub với cấu hình đã cập nhật.

## 4. Đề xuất và thực thi có duyệt

Mặc định chỉ đọc. Khi thật sự cần ghi trên bản sao thử, khởi động Hub bằng `--mode plan_and_approve`. Không cấp cho AI quyền terminal duyệt. Mỗi đề xuất gồm một hành động cố định. Không có lệnh tùy ý, macro, LISP hoặc C# do mô hình gửi.

1. Lấy trạng thái mới và gọi `native_propose` với hai mã của tài liệu và `change`. Ví dụ `{"action":"layer","name":"CS_DEMO","color":3}` để kiểm tra trước việc tạo layer. Lần xem trước chưa ghi dữ liệu. Kiểm tra `report_id`.
2. Gọi `plan_actions` với `target_id` bằng chính `document_id`, `revision` giữ nguyên và `proposal_ids` gồm đúng một mã. Đọc `diff_id` cùng báo cáo ban đầu. Kiểm tra PID, tài liệu, phiên bản, thông số, đơn vị và khả năng phục hồi. Nếu chưa chắc, không duyệt.
3. Người kiểm mở hộp thoại từ terminal tin cậy. Thay PLAN_ID và mã dự án, dùng cùng `--root` nếu có. Kiểm tra đúng nguồn, đích, PID, thông số và báo cáo. Chỉ khi đồng ý mới bấm **Duyệt kế hoạch này**. Không cần sao chép mã băm. Đóng cửa sổ, nhấn Esc hoặc Enter để từ chối. Đề xuất và kế hoạch đều có thời hạn 10 phút tính từ thời điểm tạo từng mục, lấy mốc hết hạn sớm hơn.

```powershell
& $py -m servers.local --project demo --mode plan_and_approve approve PLAN_ID --dialog
```

4. AI gọi `execute_plan` với `plan_id`, `plan_hash` và khóa `idempotency_key` duy nhất. Ứng dụng hiển thị hộp xác nhận lần cuối, mặc định từ chối. Xác minh tài liệu trước khi chọn. Thời gian xếp hàng và xác nhận tối đa 120 giây trong hạn kế hoạch. Sau xác nhận và kiểm lại tài liệu, add-in chờ kết quả thêm tối đa 120 giây.
5. Đọc biên nhận và báo cáo, kiểm tra lại trong ứng dụng. `committed` ghi nhận tác vụ ở host, chưa chứng nhận tệp đã lưu, đồng bộ hay phát hành. `not_executed` cho biết lệnh chưa bắt đầu. Nếu nhận `reconciliation_required`, giữ nguyên kết nối và tra `native_receipt` bằng `receipt_id` trong 10 phút sau khi có kết quả. Đọc [lý do tra cứu](native-bridges.md) trong `reason`. Khi thấy `RECEIPT_PENDING`, chờ rồi tra lại cùng biên nhận. Nếu không còn biên nhận hoặc mất phiên, kiểm trực tiếp trong ứng dụng. Khi đã rõ kết quả, `reason` bằng `null`. Xem chi tiết qua `read_report`. Không thử lại thao tác ghi bằng khóa khác.
6. Kế hoạch native có `reversible=false`. Không có hoàn tác tự động liên ứng dụng. Nếu cần, người phụ trách đối chiếu giao dịch trong Undo của ứng dụng hoặc khôi phục từ bản sao đã kiểm. Tệp đã xuất ra đĩa cần xử lý riêng. Rerun test Navisworks có thể thay đổi trạng thái phối hợp.

Nếu tra lại gặp `RECEIPT_NOT_FOUND`, không thể kết luận lệnh chưa chạy. Đối chiếu tài liệu, lịch sử và kết quả trong ứng dụng. Chỉ quay lại bước 1 để xem trước và duyệt đề xuất mới khi người vận hành xác nhận lệnh cũ không thể tiếp tục và chưa tạo thay đổi. Biên nhận cũ vẫn ở trạng thái `reconciliation_required` khi thiếu kết quả từ add-in.

### Bài thử Revit trên bản sao trống

Mục tiêu là kiểm tra trọn quy trình từ tạo hình đến xuất bản vẽ và hoàn tác. Chọn bản sao trống có mặt bằng Level 1 chưa đặt trên sheet, một kiểu tường Basic, một khung tên A1 ngang và không bật worksharing. Giữ nguyên view và vùng chọn trong suốt bài thử. Nếu đang chạy nhiều Revit, ghi lại PID, giờ mở và tên tài liệu của phiên thử. Chỉ gắn một PID với Hub. Dừng khi tên, PID hoặc `document_id` thay đổi.

| Bước | Thực hiện | Bằng chứng cần đối chiếu |
|---|---|---|
| 1. Ghi mốc | Đọc `view`, `selection` và các nhóm `OST_Levels`, `OST_Walls`, `OST_Sheets`, `OST_Viewports`, `OST_TitleBlocks` bằng `revit_read`. Đọc `types` riêng cho tường và khung tên. | Lưu ID, số lượng, cao độ, tỷ lệ, tên tệp và thời điểm sửa cuối. Kiểm tra báo cáo có bị giới hạn số dòng. |
| 2. Tường | Đề xuất `wall` trên Level 1 từ (0, 0) đến (3000, 0), cao 2800 mm. Chọn ID kiểu Basic lấy từ bước 1. | Sau duyệt và thực thi, đối chiếu ID, UID, loại, level và chiều dài trong biên nhận với dữ liệu đọc lại. |
| 3. Sheet | Đề xuất `sheet` với số mới, tên, ID khung tên và ID mặt bằng. Với khổ 841 × 594 mm có gốc dưới trái, có thể thử tâm (420.5, 297) mm. | Tăng một sheet, một viewport và một khung tên. Kiểm tra số sheet và ID viewport. Add-in kiểm tra giới hạn khung và nhãn trong giao dịch. |
| 4. Hồ sơ | Đề xuất `export` hai lần, mỗi lần một định dạng PDF hoặc DWG. Dùng **ID sheet mới** làm `view_id` để lấy cả khung tên. | Đối chiếu `receipt`, số byte và SHA-256 của từng tệp trong `%LOCALAPPDATA%\ConstructionSkills\Exports\<receipt>`. Mở PDF kiểm tra số tờ, tỷ lệ, vị trí tường và nhãn. Kiểm tra nội dung DWG trong trình đọc phù hợp. |
| 5. Hoàn tác | Trong **đúng phiên thử**, mở danh sách Undo. Chỉ thực hiện từng giao dịch khi thấy đúng tên trên cùng, lần lượt `Construction Skills · sheet` rồi `Construction Skills · wall`. Dừng nếu có lệnh khác xen giữa. | Đọc lại sau mỗi lần. Lần đầu còn tường, sheet và viewport đã rút. Lần sau so ID, số lượng, cao độ, view, vùng chọn và thời điểm sửa tệp với mốc đầu. Hai tệp xuất vẫn tồn tại. |

Mỗi lần ghi qua add-in của Hub dùng một kế hoạch mới và xác nhận riêng trong ứng dụng. Hộp thoại cần Python có Tkinter và bản xem trước đầy đủ. Nếu dùng terminal thuần, bỏ `--dialog` và nhập mã sau khi đã kiểm toàn bộ báo cáo. Khi chuyển bước, đọc lại `native_status`. Mã `revision` có thể đổi sau Undo do bộ đếm sự kiện. Căn cứ vào phần tử thực tế để kết luận. Không lưu bản thử lên tệp gốc, không đưa biên nhận hay dữ liệu thật vào repo.

### Dùng ánh xạ JSON đã đăng ký

CLI `servers.local add` đăng ký bản sao JSON trong cùng dự án. Khi muốn tái dùng dữ liệu có mã, có thể dùng các lệnh sau thay cho đầu vào trực tiếp.

| Công cụ | Nội dung được nhận trong v0.6.0 |
|---|---|
| `revit_query` | filter_id chứa đối tượng query, cùng dạng với revit_read |
| `revit_propose_elements` | batch_id chứa một tường thẳng với các trường của wall, bỏ khóa action |
| `revit_propose_parameters` | family_map_id chứa element_id, bindings_id chứa guid và value của Text trên instance |
| `revit_propose_export` | views_id chứa view_id, profile_id chứa `{"profile":"default"}` và format là pdf, dwg hoặc ifc |
| `docs_propose_sheets` | views_id chứa view_id, sheet_template_id chứa number, title, titleblock_id, x_mm và y_mm, tag_rules_id chứa `{"tags":[]}` |
| `navis_propose_test` | test_id là GUID test đã lưu do navis_read cung cấp |

Chưa hỗ trợ sửa link hoặc tọa độ dùng chung, xuất hàng loạt, đồng bộ CDE hay đầy đủ mọi loại đối tượng Revit trong thiết kế đích. Không suy ra mô hình không có lỗi nếu danh sách đang trống.

## 5. Chẩn đoán và ngắt kết nối

| Dấu hiệu | Xử lý |
|---|---|
| targets trả mảng rỗng | Xác minh đúng bản dựng, ứng dụng đã nạp add-in, đang dùng cùng tài khoản Windows và đã bật nút kết nối trong tài liệu |
| Không thấy công cụ | Kiểm tra đối số --native, phiên bản MCP, thư mục chạy và chế độ. mock_mode chỉ mô phỏng, không ghép nối |
| HOST_BUSY hoặc HOST_TIMEOUT | Kết thúc lệnh đang mở hoặc xử lý hộp thoại. Với thao tác ghi, luôn kiểm kết quả thật trước |
| STALE_DOCUMENT hoặc DOCUMENT_CHANGED | Đọc lại phiên bản và lập đề xuất mới từ nguồn hiện tại |
| HOST_UNAVAILABLE hoặc WRONG_TARGET | Kiểm tra lại PID. Không tự chuyển sang tiến trình khác |
| DOCUMENT_SWITCHED hoặc DRAWING_NOT_ACTIVE | Trở lại đúng tài liệu, hoặc ngắt rồi chọn lại |

Bấm Disconnect Skills trong Revit, gõ CSBRIDGEOFF trong AutoCAD hoặc bấm lại Construction Skills trong Navisworks. Để gỡ, sau khi ứng dụng đã đóng, chuyển đúng hai tệp Revit hay đúng thư mục .bundle của Construction Skills khỏi thư mục add-in. Giữ nguyên các plugin khác. Không mở dịch vụ này thành cổng mạng. Đọc [phạm vi bảo mật](../SECURITY.md) trước khi vận hành.
