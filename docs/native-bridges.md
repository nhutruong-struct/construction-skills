# Phụ lục kỹ thuật · Cầu nối Revit, AutoCAD và Navisworks

**Add-in Construction Skills 0.4.0, giao thức 2.** Các skill ưu tiên RevitBridge và AutoCADBridge đã có trong ứng dụng AI. Xem [hướng dẫn Phase 2](phase2.md) để chọn cầu nối. Tài liệu kỹ thuật này mô tả riêng phương án dùng add-in của Construction Skills. Từng người dùng chủ động bật kết nối và chọn đúng tiến trình trong Hub.

| Add-in | Bản dựng đích | Có thể đọc | Có thể đề xuất sau khi kiểm tra |
|---|---|---|---|
| [Revit](../native/Revit/README.md) | 2024, .NET Framework 4.8 | View, lựa chọn, category, type, tham số chia sẻ Text, liên kết | Một tường Basic thẳng, một giá trị Text chia sẻ trên instance, một tờ kèm viewport, xuất một view PDF/DWG/IFC |
| [AutoCAD](../native/AutoCAD/README.md) | 2024, .NET Framework 4.8 và 2025, .NET 8 | Bản vẽ hiện hành, layer, đối tượng theo layer | Một layer hoặc một đoạn thẳng |
| [Navisworks Manage](../native/Navisworks/README.md) | 2026, .NET Framework 4.8 | Mô hình thành phần, lựa chọn, phép kiểm và kết quả đã lưu | Chạy lại một phép kiểm trên bản sao NWF |

[Hub](../servers/native.py) gọi [Windows named pipe](../servers/native_pipe.py) đã gắn PID. [Add-in](../native/Shared/Bridge.cs) kiểm phiên và dấu phiên bản tài liệu. Mỗi yêu cầu tối đa 16 KiB, phản hồi tối đa 512 KiB và 200 dòng. Bộ thử Windows dùng tiến trình thử, không thay thế nghiệm thu trong từng ứng dụng. Luôn kiểm tra bản dựng và bản cập nhật cụ thể trước khi sử dụng.

Tên pipe được tính theo host và PID. Quyền truy cập giới hạn theo tài khoản Windows. Chương trình khác chạy cùng tài khoản vẫn có thể đọc dữ liệu qua pipe. Không có chữ ký phê duyệt độc lập hoặc xác thực hai chiều theo ứng dụng. Xem [ranh giới tin cậy](../SECURITY.md).

## Các mục tiêu mở rộng sau v0.3.0

Bảng sau là kế hoạch kiểm thử các đời phần mềm, gồm cả các phiên bản tương lai của add-in. Chỉ dùng bản dựng đúng phiên bản trong bảng phạm vi ở trên.

| Ứng dụng | Lựa chọn triển khai đầu tiên | Điều kiện bật tính năng |
|---|---|---|
| Revit | Tệp `.addin`, tham chiếu `RevitAPI` và `RevitAPIUI` đúng bản, ưu tiên Revit 2027 trên .NET 10. | Khi mở rộng sang 2026 phải phân biệt các bản trước 2026.5 dùng .NET 8 và từ 2026.5 dùng .NET 10. Kiểm tra riêng phiên bản IFC exporter. Xem [Revit 2027](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-WhatsNew/files/GUID-8D7A4715-EAF8-4BD1-BE78-061F900D0BCE.htm) và [yêu cầu cho Revit 2026](https://help.autodesk.com/view/RVT/2026/ENU/?caas=caas%2Fsfdcarticles%2Fsfdcarticles%2FSystem-requirements-for-Revit-2026-products.html). |
| AutoCAD đầy đủ trên Windows | Gói `.bundle` có `PackageContents.xml`, ưu tiên AutoCAD 2027, .NET 10. | Dự án .NET 8 cho đời 2025/2026 cần được biên dịch lại khi chuyển lên 2027. Chỉ nạp từ vị trí được tin cậy, giữ nguyên `SECURELOAD`. Xem [hướng dẫn chuyển phiên bản](https://help.autodesk.com/view/OARX/2027/ENU/?guid=OARX-ManagedRefGuide-_NET_Migration_Guide) và [cơ chế nạp ứng dụng](https://help.autodesk.com/cloudhelp/2026/ENU/AutoCAD-Customization/files/GUID-E69C877D-F84B-4282-807D-E084C931D533.htm). |
| Navisworks | Plug-in .NET Framework 4.8 cho Manage 2026, mỗi đời sản phẩm dùng một DLL đã kiểm thử riêng. | Phân biệt Manage và Simulate, kiểm tra Object Enabler theo bản cập nhật. Chỉ Manage có [Clash Detective](https://help.autodesk.com/cloudhelp/2026/ENU/Navisworks-Clash-Detective/files/GUID-36D9904E-12F3-4F82-8DD3-C2103DB0BC29.htm). Xem [hướng dẫn phát hành](https://aps.autodesk.com/marketplace/publisher-center/navisworks-publisher-guidelines) và [lưu ý tương thích của Autodesk](https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Clarification-on-NET-8-and-NET-10-Support-for-Autodesk-2026-PDMC-Applications.html). |

Lúc bắt tay, đối chiếu sản phẩm, edition, số build, kiến trúc CPU, runtime, phiên bản add-in, phiên bản hợp đồng nội bộ và danh sách thao tác đã kiểm thử. Chỉ cung cấp giao của các thao tác được hỗ trợ, quyền người dùng và chính sách dự án. Nếu không khớp phiên bản thì chặn kết nối tới host đó và trả lý do cho người vận hành.

Kho công khai chứa mã kết nối do dự án viết và dữ liệu thử có quyền phân phối. Máy dựng bản native tham chiếu SDK cài riêng với `Copy Local = false` cho các assembly do ứng dụng cung cấp. Trước khi phát hành hoặc vận hành dưới dạng dịch vụ, kiểm tra quyền phát triển, phân phối và sử dụng của từng sản phẩm theo [điều khoản Autodesk, mục 8.1 và 8.3](https://www.autodesk.com/company/terms-of-use/en/general-terms) và giấy phép SDK tương ứng. Giấy phép của repository chỉ bao phủ phần dự án có quyền cấp phép.

Hai lựa chọn mở rộng cần đánh giá riêng. [Revit Public MCP Server](https://help.autodesk.com/cloudhelp/2027/ENU/Revit-GetStarted/files/GUID-80B05F4F-1642-46BD-ACED-699D3125AEB9.htm) ở trạng thái Tech Preview có thể làm nguồn truy vấn khi công cụ cụ thể đã qua kiểm thử và giới hạn được quyền truy cập. [APS Automation](https://aps.autodesk.com/en/docs/design-automation/v3/overview) là hướng xử lý Revit trên đám mây khi khách hàng cho phép truyền tệp và đã thiết lập quyền, hạn mức, ngân sách. Không tự động chuyển tệp dự án sang dịch vụ này khi mất kết nối desktop.

## Đường đi của một yêu cầu

Hub giữ tên pipe `ConstructionSkills.v1` và gửi riêng yêu cầu `status` bằng phong bì 1 để nhận diện add-in cũ. Phản hồi phải có `protocol_version` bằng 2. Thiếu trường này hoặc trả 1 thì Hub dừng với `ADDIN_OUTDATED`. Phiên bản khác không hỗ trợ trả `UNSUPPORTED_PROTOCOL`. Mọi lệnh sau đó đều dùng giao thức 2. Nếu đang dùng 0.3.1, chủ repo cần dựng và cài lại add-in 0.4.0 khi không có phiên thử khác đang chạy.

Nếu máy khách còn giữ `document_id` từ trước khi nâng Hub, lần đọc hoặc xem trước đầu tiên với mã chưa xác minh sẽ tự kiểm `status` tại đúng PID. Hub dừng trước khi gửi lệnh nếu giao thức cũ, phiên thay đổi hoặc lần sửa không khớp. Việc tra biên nhận vẫn dùng đúng mã yêu cầu và phiên gốc.

```mermaid
sequenceDiagram
    participant H as MCP Hub
    participant B as Điều phối cục bộ
    participant P as Add-in trong ứng dụng
    participant U as Kỹ sư
    H->>B: native_status và native_propose
    B->>P: Truy vấn trạng thái, kiểm tham số
    P-->>B: Dữ liệu, phiên, phiên bản, mã xem trước
    B-->>H: proposal_id và report_id
    H->>B: plan_actions với đúng đích và phiên bản
    B->>U: CLI hiển thị kế hoạch và mã băm
    U-->>B: Soát báo cáo và duyệt một kế hoạch bằng hộp thoại hoặc CLI
    H->>B: execute_plan tham chiếu kế hoạch đã lưu
    B->>B: Lưu biên nhận tạm và khóa chống lặp
    B->>P: Thao tác kèm mã xem trước dùng một lần
    P->>U: Xác nhận trực tiếp trong ứng dụng
    U-->>P: Chấp thuận một lần
    P->>P: Kiểm tra lại, thực thi, xác minh
    P-->>B: Kết quả của một thao tác
    B-->>H: Tóm tắt và tham chiếu báo cáo
```

Mã xem trước có hiệu lực 600 giây kể từ khi add-in cấp. Kế hoạch hết hạn chậm nhất cùng lúc với mã. Khi chạy, thời gian xếp hàng và xác nhận tối đa 120 giây, giới hạn bởi thời gian còn lại của kế hoạch. Sau khi người vận hành đồng ý, add-in kiểm tra lại tài liệu rồi kiểm lại cả hạn lệnh và hạn mã ngay khi nhận lượt thi hành. Lệnh có thêm 120 giây để trả kết quả. Nếu lệnh kéo dài hơn, Hub không cưỡng bức dừng giao dịch.

| Trạng thái biên nhận | Cách xử lý |
|---|---|
| `committed` | Đã có kết quả từ add-in. Đọc báo cáo để kiểm tra ID, tệp xuất hoặc kết quả phép kiểm. Việc lưu tài liệu, đồng bộ và phát hành cần xác minh riêng. |
| `not_executed` | Hub chưa gửi được lệnh hoặc add-in xác nhận từ chối trước khi gọi hàm thực thi, chẳng hạn `OPERATOR_DECLINED`, `PREVIEW_EXPIRED` hay `HOST_BUSY`. Đề xuất và khóa cũ vẫn bị khóa. Chỉ lập đề xuất mới khi người vận hành yêu cầu. |
| `reconciliation_required` | Chưa rõ kết quả. Giữ nguyên khóa, tra `native_receipt` rồi đọc `report_id` và đối chiếu trong ứng dụng. Không gửi lại lệnh ghi. |

Gọi `native_receipt` với duy nhất `receipt_id` do Hub cấp trong đúng dự án và với đúng PID, kể cả ở `read_only`. Nếu chưa có kết quả cuối, Hub dùng mã yêu cầu đã lưu trước khi gửi, phiên, hành động và phiên bản gốc để tra cứu. Lệnh tra cứu không gửi tham số thay đổi hoặc mã cho phép ghi. Hub cập nhật biên nhận trong kho cục bộ khi tìm thấy kết quả xác định. Cùng khóa chống lặp trả biên nhận đã lưu. Không có Undo tự động.

Trường `reason` của `native_receipt` bằng `null` khi đã xác định được kết quả. Đọc lý do từ chối như `REVIT_BUSY` hoặc `AUTOCAD_BUSY` trong báo cáo. Khi còn `reconciliation_required`, xử lý theo lý do tra cứu.

| `reason` | Cách đối chiếu |
|---|---|
| `RECEIPT_PENDING` | Add-in chưa có kết quả cuối. Chờ rồi tra lại cùng biên nhận. |
| `HOST_BUSY`, `HOST_TIMEOUT` | Phiên bận hoặc quá hạn phản hồi. Kiểm tra phiên trước khi tra lại. |
| `RECEIPT_NOT_FOUND` | Không có bản ghi khớp, có thể đã hết hạn lưu. Kiểm trực tiếp trong ứng dụng. |
| `SESSION_CHANGED`, `HOST_UNAVAILABLE` hoặc lỗi khác | Xác minh tiến trình, tài liệu và trạng thái thực. Không thể suy ra lệnh cũ đã chạy hay chưa. |

Nếu add-in kết nối lại cùng PID trước khi nhận lệnh thi hành, Hub chỉ ghi `not_executed` khi phản hồi từ đúng tiến trình xác nhận từ chối trước khi chạy và trả lại đúng mã phiên đã yêu cầu. Khi tra cứu, phiên mới không thể xác nhận thay cho phiên cũ.

Add-in kiểm mã xem trước, hạn của mã, lần sửa ghi trong yêu cầu, hành động và đối số. Mã sai không chiếm chỗ. Với mã hợp lệ, add-in đánh dấu mã đã dùng cùng lúc với việc giữ biên nhận, trước khi chuyển lệnh sang luồng giao diện. Nếu ứng dụng bận, tài liệu đã đổi hoặc người vận hành từ chối, chỉ được tra lại biên nhận. Muốn thử lại phải xem trước và duyệt lại. Luồng giao diện vẫn kiểm tài liệu ngay trước khi hỏi và sau khi người vận hành đồng ý.

Mỗi phiên giữ tối đa 64 biên nhận cho lệnh đã bắt đầu thi hành. Chỉ sau khi người vận hành đồng ý và add-in kiểm lại tài liệu, hạn yêu cầu cùng hạn mã xem trước, biên nhận mới chuyển vào nhóm này. Lệnh đang chạy giữ chỗ đến khi có kết quả. Nếu hàm thi hành báo lỗi, vẫn cần đối chiếu vì tài liệu có thể đã thay đổi. Khi nhóm này đầy hoặc luồng giao diện đang bận, yêu cầu hợp lệ mới nhận `HOST_BUSY`.

Mã xem trước, biên nhận đang chờ xác nhận và biên nhận bị từ chối trước khi thi hành dùng chung 128 chỗ riêng, trong đó tối đa 64 mã xem trước còn hiệu lực. Ví dụ, sau 64 lần từ chối do tài liệu đổi hoặc quá hạn, vẫn còn đủ 64 lượt xem trước và 64 chỗ thi hành nếu trước đó cả hai nhóm đều trống. Khi chạm một trong hai giới hạn của nhóm xem trước, lượt mới nhận `PREVIEW_LIMIT`. Mã hết hạn sau 10 phút. Mọi biên nhận được giữ trong bộ nhớ của phiên 10 phút kể từ khi có kết quả. Add-in thu hồi chỗ hết hạn khi nhận yêu cầu xem trước, thi hành hoặc tra biên nhận.

Nếu **mã xem trước** đã hết hạn khi yêu cầu đến, add-in không còn căn cứ xác thực mã. Yêu cầu mới bị từ chối trực tiếp với `PREVIEW_EXPIRED` và không được cấp biên nhận. Nếu mất phản hồi này và tra lại gặp `RECEIPT_NOT_FOUND`, Hub vẫn giữ `reconciliation_required`. Trường hợp chỉ **yêu cầu thi hành** quá hạn trong khi mã còn hiệu lực vẫn có biên nhận từ chối `REQUEST_EXPIRED`.

Khi không còn biên nhận để tra, kiểm tra tài liệu, lịch sử giao dịch và kết quả liên quan trong ứng dụng. Nếu lệnh còn chờ, đang chạy hoặc chưa xác định được kết quả, dừng tại đây. Nếu đã có thay đổi thì kiểm tra thay đổi đó, không lặp lại thao tác. Chỉ khi người vận hành đã xác nhận lệnh cũ không thể tiếp tục và chưa tạo thay đổi mới được xem trước, lập và duyệt đề xuất mới. Thao tác đối chiếu thủ công không đổi trạng thái của biên nhận cũ trong Hub.

Trong lúc một hàm đang chạy, kể cả sau khi hết thời gian chờ, chốt ở [BridgeServer](../native/Shared/Bridge.cs) chặn yêu cầu lồng vào luồng giao diện của cả ba ứng dụng. Việc tra biên nhận không dùng luồng giao diện. Nếu phiên đã đóng, bộ nhớ hết hạn hoặc lệnh chưa kết thúc, việc thiếu biên nhận không chứng minh rằng chưa ghi.

Chạy `python -B -m unittest tests.test_native_package` để kiểm số giao thức trong tài liệu và phép so bốn thành phần phiên bản DLL. Chạy `python -B native/Smoke/check.py` trên Windows để kiểm DLL Smoke đúng phiên bản, sai phiên bản và cũ hơn nguồn. Các ca mô phỏng gồm giao thức cũ, mã tài liệu cũ, 64 giấy phép sai, dùng lại một mã khi tài liệu đổi, 64 mã riêng khi tài liệu đổi hoặc quá hạn, mất phản hồi `HOST_BUSY`, đầy chỗ, xác nhận muộn, thực thi kéo dài và tra lại biên nhận. Chỉ tiến trình thử dùng thời gian chờ rút ngắn và câu trả lời giả lập. Các thay đổi này chưa được thử trong Revit, AutoCAD hoặc Navisworks.

### Kiểm tra tệp trước khi đóng gói

[Kịch bản đóng gói](../native/package.py) đọc phiên bản số trong tài nguyên Windows của DLL, kiểm tra .NET đích và so thời gian sửa tệp với mã C# cùng dự án, mã dùng chung và tệp dự án. Cần dựng lại nếu DLL cũ hơn nguồn. Thời gian sửa chỉ giúp phát hiện bản dựng cũ trên máy. Hãy kiểm tra nguồn bản dựng và đối chiếu mã băm của gói qua kênh tin cậy.

[Kịch bản bổ sung cho dwg-mcp 2.1.2](../native/AutoCAD/Add-DwgBridge2025.ps1) chỉ dành cho bản phát triển cũ. Không dùng với 2.6.0. Tham số bắt buộc `-ExpectedSHA256` là SHA-256 của bản kê do bên dựng tin cậy cung cấp độc lập. Mỗi dòng ghi mã SHA-256 chữ thường của tệp, hai dấu cách, tên tệp dùng dấu `/` rồi xuống dòng LF, kể cả dòng cuối. Mã hóa UTF-8 không BOM. Dòng đầu là `dwg-mcp.exe`, tiếp theo là mười tệp theo đúng thứ tự trong `$files` của kịch bản. Dùng `-WhatIf` để kiểm trước. Nếu thiếu mã băm, có liên kết chuyển hướng, sai phiên bản hoặc mã băm không khớp, dừng cài đặt.

## Thiết kế đích và điều kiện nghiệm thu mở rộng

Những mục còn lại mô tả kiến trúc đích. Các yêu cầu như xác thực hai chiều, chữ ký người duyệt, giao dịch nhiều lô, bù trừ sau khi ghi và kết nối CDE vẫn cần triển khai riêng. Tham khảo bảng đầu trang để biết các lệnh đang có.

### Bảo vệ kênh cục bộ

1. Tạo Windows named pipe riêng cho từng phiên đăng nhập và tiến trình host, với tên ngẫu nhiên và từ chối kết nối mạng. Dùng danh sách quyền truy cập (DACL) theo logon SID, chỉ cấp quyền đọc và ghi dữ liệu cần thiết, cấm phía khách tạo thêm phiên bản pipe. Cấu hình mặc định có thể cấp quyền đọc rộng. Xem [Microsoft về phạm vi truy cập](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipes) và [quyền named pipe](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights).
2. Ghép nối trực tiếp trong giao diện kỹ sư, ghim danh tính khóa của hai đầu và xác thực hai chiều bằng thư viện chuẩn. Ràng buộc phiên bảo mật với thử thách ngẫu nhiên, mã phiên và thời hạn. Xác minh số thứ tự thông điệp, từ chối phát lại. Tên pipe, PID và SID không đủ để phân biệt các ứng dụng cùng tài khoản. Thu hồi khóa phiên khi thoát hoặc ngắt ghép nối.
3. Khi Hub ở máy chủ, bộ điều phối chủ động mở kết nối TLS xác thực hai chiều tới máy chủ đã cấu hình. Giới hạn theo tổ chức, tài khoản, dự án, máy trạm, phiên và tài liệu. Không mở cổng điều khiển trực tiếp vào ứng dụng. Không chuyển token CDE hay thông tin đăng nhập Autodesk qua mô hình.
4. Chỉ nhận dữ liệu theo schema và danh sách thao tác cố định. Giá trị khởi điểm để đo tải là 1 MiB mỗi thông điệp điều khiển và 32 yêu cầu chờ mỗi host. Trả lỗi quá tải có thời gian thử lại trước khi xếp hàng. Tệp lớn dùng mã tham chiếu có kiểm tra quyền, hàm băm và thời hạn. Chặn đường dẫn tuyệt đối do mô hình đưa vào, UNC, thiết bị, luồng dữ liệu phụ và điểm chuyển hướng ra ngoài thư mục đã cấp.
5. Không nhận chuỗi shell, C#, Python, AutoLISP, macro, lệnh CAD tùy ý hoặc tên assembly cần nạp. Coi tên layer, nội dung parameter, ghi chú và metadata liên kết là dữ liệu không đáng tin. Chỉ ghi nhật ký mã tương quan, người thực hiện và người duyệt, phiên bản, hàm băm, số lượng, thời gian và kết quả. Ảnh trước/sau đầy đủ được mã hóa, phân quyền và lưu theo chính sách dự án.

### Ba chế độ và điều kiện ghi

| Chế độ | Hành vi tại add-in |
|---|---|
| `read_only` | Cho phép truy vấn đã giới hạn và đọc kết quả có sẵn. Chặn sửa mô hình, checkout, mở hoặc đổi tài liệu, tạo tệp xuất native, chạy lại test có thay đổi trạng thái, lưu và đồng bộ. |
| `plan_and_approve` | `plan_actions` chỉ đọc để tính chênh lệch. `execute_plan` chỉ nhận tham chiếu tới kế hoạch đã đóng băng và đã được kỹ sư duyệt. Mọi thay đổi tham số, nguồn dữ liệu, đích xuất hoặc phạm vi phải lập lại kế hoạch. |
| `mock_mode` | Thay toàn bộ lớp kết nối bằng dữ liệu giả lập và đồng hồ kiểm thử. Không nạp SDK, kết nối IPC, gắn tài liệu thật hoặc gọi CDE. Biên nhận gắn cờ mô phỏng và không được dùng để cấp quyền ở phiên thật. |

Một kế hoạch chứa danh sách đích đã giải quyết thành định danh cụ thể, ảnh trước, giá trị dự kiến sau thay đổi, đơn vị, phép biến đổi tọa độ, lô thực thi, tác động phụ, điều kiện dừng và cách phục hồi. Đưa các yếu tố đó cùng tổ chức, dự án, người đề nghị, phiên host, phiên tài liệu, phiên bản bộ xử lý và thời điểm hết hạn vào nội dung đã chuẩn hóa để tính SHA-256. Kết quả phê duyệt gắn người duyệt, nội dung băm và phạm vi quyền. Dấu băm một mình không chứng minh đã duyệt.

Trước khi thực thi, bộ điều phối kiểm tra quyền còn hiệu lực, ghi nguyên tử khóa chống lặp và đánh dấu quyền duyệt đã được dành cho đúng lần chạy. Add-in kiểm tra chữ ký của bằng chứng duyệt và đọc lại trạng thái trong ngữ cảnh API ngay trước khi ghi. Khi có nhiều lô, mỗi lô đối chiếu cả các thay đổi hợp lệ do chính lô trước tạo ra. Dừng nếu có sai lệch bên ngoài. Chỉ một lệnh ghi được hoạt động trên một tài liệu. Không giữ transaction, khóa tài liệu hay luồng giao diện trong lúc đợi duyệt hoặc đợi mạng.

**Ví dụ.** Kỹ sư duyệt đổi tham số chống cháy trên 12 cửa. Nếu tham số gắn với Type có 46 instance, trình lập kế hoạch phải hiển thị đủ 46 đối tượng bị ảnh hưởng hoặc đề xuất nhân bản Type cho 12 cửa. Nếu một cửa đã đổi Type trong lúc đợi duyệt, hủy hiệu lực kế hoạch. Không tự lọc còn 11 cửa.

## Revit · Ngữ cảnh API, transaction và nhận dạng

1. Khởi tạo `IExternalEventHandler` và `ExternalEvent.Create(...)` trong ngữ cảnh API hợp lệ. Luồng IPC chỉ xếp dữ liệu bất biến vào hàng đợi và yêu cầu đánh thức qua `ExternalEvent.Raise()`. Mọi thao tác đọc và ghi tài liệu chạy bên trong `IExternalEventHandler.Execute(UIApplication)`. Revit có thể trì hoãn xử lý khi đang sửa hoặc chạy lệnh khác. Xem [External Events](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API/files/Revit_API_Developers_Guide/Advanced_Topics/Revit_API_Revit_API_Developers_Guide_Advanced_Topics_External_Events_html.html) và [Raise](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/13bf4411-c400-dcd2-458c-7f09357d9ecb.htm).
2. Xử lý kết quả [ExternalEventRequest](https://help.autodesk.com/view/RVT/2026/ENU/?guid=f3a47284-4a83-d8f7-8d97-8235de7be1ba) riêng với kết quả công việc. `Accepted` xác nhận tín hiệu đã vào hàng đợi. `Pending` cho biết còn tín hiệu trước, giữ yêu cầu mới trong hàng đợi nội bộ. Với `TimedOut` chỉ thử lại tín hiệu có giới hạn. Với `Denied` dừng nhận việc và kiểm tra handler. Sau mỗi callback, kiểm tra nguyên tử còn việc trước khi ngừng phát tín hiệu để tránh bỏ sót yêu cầu đến đồng thời.
3. Phân giải lại đúng tài liệu theo mã phiên mở và định danh mô hình. Với phần tử dùng `UniqueId` trong phạm vi tài liệu. Với liên kết cần thêm định danh instance của link và phép biến đổi. [DocumentChanged](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/988dd6cf-fcaa-85d2-622d-c50f13917a13.htm) chỉ cập nhật bộ đếm thay đổi cục bộ sau commit, undo, redo. Khi tài liệu đóng, vô hiệu mọi handle liên quan. Khi đọc nhiều lô, hủy snapshot nếu phiên bản nguồn đổi giữa chừng.
4. Kiểm tra trạng thái chỉ đọc, loại tài liệu, workset, phase, design option, giới hạn chỉnh sửa và quyền sở hữu. Dữ liệu `GetCheckoutStatus` có thể cũ. Nếu kế hoạch đã cho phép mượn phần tử thì kiểm tra kết quả checkout thực tế và độ mới so với central. Ghi riêng các phần tử đã mượn dù sau đó giao dịch thất bại. Xem [WorksharingUtils](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/ae7857a0-4e9b-f9c1-84c7-8b250af68068.htm).
5. Với một lô có thể hoàn thành trong callback, dùng một `Transaction`. Nếu cần nhiều transaction trong lô, mở `TransactionGroup` trước, xác minh sau khi các transaction con kết thúc rồi `Assimilate()` để có một mục Undo. Nếu lỗi, rollback trong phạm vi còn mở khi Revit cho phép. `Commit()` có thể trả `RolledBack` hoặc `Pending`. Khi chờ xử lý lỗi, tạm dừng hàng đợi ghi, sử dụng cơ chế finalizer được hỗ trợ và chỉ kết luận sau khi có trạng thái cuối. Không tự động bỏ qua cảnh báo. Xem [Commit](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/32714010-7138-f64f-8fde-a310354448e3.htm) và [Assimilate](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/158471e4-5554-16ed-f9bf-f7499b86309c.htm).
6. Chỉ đưa các bản sao giá trị thuần túy ra worker. Không truyền `Document`, `Element`, đối tượng hình học hay bộ duyệt còn phụ thuộc API qua các luồng. Chia yêu cầu lớn thành các callback độc lập, mỗi lô có điểm kiểm tra và biên nhận. Khi tắt add-in, dừng nhận việc, hủy yêu cầu chưa chạy, gỡ sự kiện và giải phóng `ExternalEvent`.

| Nghiệp vụ | Kiểm tra trước khi thực hiện và bằng chứng sau khi thực hiện |
|---|---|
| Tường, cột, dầm, sàn, MEP | Xác nhận Type, Level, trục, offset, đường bao hợp lệ, tham chiếu host, hướng, hệ MEP và connector. Dùng [UnitUtils](https://help.autodesk.com/view/RVT/2026/ENU/?guid=Revit_API_Revit_API_Developers_Guide_Introduction_Application_and_Document_Units_html) theo đại lượng. Sau tái tạo, đối chiếu kích thước, vị trí, kết nối và định danh mới. |
| Family, Type, tham số chia sẻ | Đối chiếu GUID, kiểu dữ liệu, danh mục, ràng buộc Type/Instance, công thức và quyền ghi. Chặn sửa hàng loạt theo tên hiển thị trùng nhau. Tách cập nhật tệp định nghĩa dùng chung khỏi giao dịch trong tài liệu. |
| Link, grid, tọa độ | Lưu ma trận, đơn vị, mốc và hướng chuyển đổi nguồn → đích. Đối chiếu ít nhất ba điểm khống chế không thẳng hàng với sai số do dự án quy định. Thay đổi tọa độ dùng chung hoặc ghi sang tài liệu liên kết phải có kế hoạch riêng. |
| Sheet, viewport, tag, xuất hồ sơ | Kiểm tra mã tờ duy nhất, khung tên, khả năng đặt view, vùng in, chồng lấn, tham chiếu tag và phiên bản cấu hình xuất. Xuất từng lô sang thư mục tạm riêng rồi kiểm tra nội dung, số trang hoặc tệp, và hàm băm. [Xuất IFC bằng Revit API](https://help.autodesk.com/cloudhelp/2026/ENU/Revit-API-MainReference/files/html/7efa4eb3-8d94-b8e7-f608-3dbae751331d.htm) cần transaction đang mở. Kiểm tra điều kiện riêng của DWG và PDF. Tệp đã ghi trên đĩa tồn tại độc lập với Undo của mô hình. |

## AutoCAD · Ngữ cảnh lệnh và khóa tài liệu

- Đưa công việc từ hàng đợi vào giao diện AutoCAD rồi dùng [`ExecuteInCommandContextAsync`](https://blog.autodesk.io/creating-a-sample-autocad-plugin-with-net-80-and-ccli-for-autocad-2025/) khi cần ngữ cảnh lệnh. Xác nhận lại đúng database và phiên tài liệu ngay trong callback. Dùng [`DocumentLock`](https://help.autodesk.com/cloudhelp/2026/ENU/OARX-DevGuide-Managed/files/GUID-A2CD7540-69C5-4085-BCE8-2A8ACE16BFDD.htm) khi ghi từ giao diện không chặn, COM, lệnh `Session` hay vào tài liệu khác. Lệnh thông thường trong tài liệu hiện hành đã có ngữ cảnh khóa phù hợp.
- Nhận dạng bằng định danh tài liệu và [handle đối tượng](https://help.autodesk.com/view/ACD/2026/ENU/?caas=caas%2Fdocumentation%2FACD%2F2014%2FENU%2Ffiles%2FGUID-8D56532D-2B17-48D1-8C81-B4AD89603A1C-htm.html), phân giải sang `ObjectId` tại lúc chạy. Xác nhận Model Space/Paper Space, WCS/UCS, đơn vị nguồn, layer khóa, Xref và kiểu đối tượng. Nếu bản vẽ không khai báo đơn vị, yêu cầu ánh xạ dự án đã xác nhận trước khi quy đổi.
- Dùng `TransactionManager.StartTransaction()` để kiểm tra bảng layer, block và style, sau đó mới thêm hoặc sửa entity. Kiểm tra thuộc tính block, liên kết dim, vòng kín của hatch, tỷ lệ viewport và layout. Kết thúc bằng [`Commit` hoặc `Abort` và `Dispose`](https://help.autodesk.com/view/ACD/2026/ENU/?caas=caas%2Fdocumentation%2FACD%2F2014%2FENU%2Ffiles%2FGUID-C3DE4301-EAC3-4745-A434-9F28EE87AB73-htm.html) rồi giải phóng khóa. Lưu DWG và plot là các bước riêng, có bằng chứng riêng.
- COM hoặc AutoLISP chỉ dành cho hàm cố định đã được kiểm duyệt và đóng gói. [`SendStringToExecute`](https://help.autodesk.com/cloudhelp/2026/ENU/OARX-DevGuide-Managed/files/GUID-F4A36181-39FB-4923-A2AF-3333945DB289.htm) chạy bất đồng bộ. Không suy ra thành công từ việc đã gửi chuỗi lệnh. Với DXF độc lập, bảo toàn tệp nguồn, tạo bản sao và báo các đối tượng proxy, font hay liên kết mà bộ xử lý chưa kiểm chứng được.

## Navisworks · Mô hình tổng hợp và kiểm tra va chạm

- Ưu tiên [plug-in .NET](https://aps.autodesk.com/developer/overview/navisworks-api) trong ứng dụng. Đưa yêu cầu về luồng giao diện thông qua bộ điều phối được khởi tạo ở luồng đó. Tuần tự hóa truy cập tài liệu, cây model và test. Chỉ chuyển bản sao dữ liệu sang worker để phân nhóm, đối chiếu hoặc tạo BCF. [Autodesk Support xác nhận giới hạn đa luồng của API](https://forums.autodesk.com/t5/navisworks-api-forum/startinteractiv-endinteractive-beginprogress-endprogress/td-p/6263297).
- Lưu danh sách mô hình nguồn và phiên bản, phép biến đổi, đơn vị, hai tập chọn đã giải quyết, loại test, dung sai, quy tắc bỏ qua và phiên bản động cơ. Tách kết quả đã lưu khỏi kết quả vừa chạy. Nếu nguồn hoặc thiết lập thay đổi, đánh dấu kết quả cũ như hướng dẫn của [Clash Detective](https://help.autodesk.com/view/NAV/2026/ENU/?guid=GUID-5B9E814A-A77E-45F1-B7C7-14BF67BB75B5).
- Mỗi test có thể thay đổi dữ liệu phối hợp. Chạy trên bản sao được duyệt khi có thể. Kiểm tra đủ liên kết và Object Enabler trước khi tuyên bố không có va chạm. Không tự đổi động cơ sang OpenBIM khi thiếu Manage vì thuật toán, mức chia lưới và quy tắc bỏ qua có thể khác nhau.
- Giữ khóa liên kết từ định danh nguồn và hai phần tử tới GUID của BCF topic. Giữ nguyên mã test, trạng thái nguồn, viewpoint và lịch sử trao đổi. Nếu thiếu ánh xạ duy nhất sang IFC GlobalId, đưa vào danh sách cần đối soát. Trạng thái va chạm trong host không tự đóng issue trên CDE.

## Phục hồi và tiêu chí nghiệm thu

Ghi nhật ký bền vững trước khi chuyển việc sang host và lưu biên nhận ngay khi có kết quả. Tách trạng thái mô hình trong bộ nhớ, tệp đã lưu, lần đồng bộ central và phiên bản đã phát hành trên CDE. Chỉ thông báo từng bước thành công khi có bằng chứng của bước đó.

| Tình huống thử | Điều kiện đạt |
|---|---|
| Người dùng chuyển sang tài liệu trùng tên, đóng rồi mở lại, sửa Type hoặc đổi tọa độ sau duyệt | Không ghi. Trả nguyên nhân sai lệch cùng tham chiếu tới kế hoạch phải tạo lại. |
| Cùng lệnh được gửi hai lần, hoặc mất kết nối ngay sau commit | Trả lại biên nhận cũ nếu đã biết. Nếu chưa biết, khóa lần chạy, đối soát ảnh trước/sau và nhật ký host. Không tự chạy lại thao tác ghi khi chưa rõ kết quả. |
| Lô 1 thành công, lô 2 lỗi, lô 3 chưa chạy | Hủy phần đang mở nếu được phép. Báo riêng từng lô. Lập kế hoạch đảo lô 1 dựa trên ảnh trước và chỉ thực thi sau duyệt nếu dữ liệu còn khớp ảnh sau. |
| Kỹ sư hủy giữa một lệnh native không thể ngắt | Đánh dấu đã yêu cầu hủy, ngừng xếp lô mới và chờ ranh giới an toàn. Nếu host đã commit, ghi nhận hiệu ứng thực. Không ép đóng ứng dụng. |
| Đã xuất tệp nhưng tải lên CDE thất bại | Giữ tệp tạm có kiểm soát, đối chiếu hàm băm và trạng thái đích trước khi thử lại phần phát hành. Không lặp bước tạo đối tượng. |
| Thao tác phá hủy không thể đảo an toàn | Chặn trước khi chạy nếu thiếu bản sao phục hồi đã kiểm chứng và quyền duyệt phù hợp. Với dự án đã đồng bộ, lập phương án khôi phục theo phiên bản cùng BIM Manager. Không gọi Undo toàn cục theo số bước. |
| Agent giả mạo quyền, đổi nội dung sau duyệt, đọc chéo dự án, phát lại thông điệp, gửi lệnh CAD dạng chuỗi hoặc đường dẫn thoát thư mục | Từ chối trước API native. Kiểm tra nhật ký có mã sự kiện và không lộ bí mật. |

**Kiểm thử công khai** dùng cùng bộ ca kiểm thử hợp đồng với adapter mô phỏng. Chạy tình huống thành công, lỗi, trễ, hủy, mất kết nối và xung đột. Cố định đồng hồ và nguồn sinh ID, so sánh thay đổi theo ngữ nghĩa gồm định danh, đơn vị, số lượng và sai số.

**Kiểm thử native** chạy trên máy Windows riêng có quyền sử dụng phần mềm, với mô hình tổng hợp có thể khôi phục. Chỉ chạy mã đã qua xét duyệt trên máy đó. Kiểm tra trực tiếp thứ tự callback, khóa, rollback, tải lại tệp, kết quả xuất, khả năng phản hồi của giao diện và việc giải phóng tài nguyên khi đóng tài liệu. Công bố phiên bản đã thử và các ca chưa đạt theo từng tính năng. Kết quả mock chỉ chứng minh hành vi của hợp đồng mô phỏng.

Khi đổi tài liệu hoặc ứng dụng đang bận, Hub chỉ ghi `not_executed` nếu cầu nối xác nhận chưa bắt đầu và các mã phiên, yêu cầu, tiến trình đều khớp. Cùng mã lỗi sau khi bắt đầu vẫn phải đối chiếu kết quả.
