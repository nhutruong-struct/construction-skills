# Biên bản kiểm tra trước phiên bản 1.0 · Construction Skills

[Kết quả v0.36.0](acceptance-35.md) · 360 ca theo nghề, 108 câu giao việc, 324 tình huống phải dừng và 12 tuyến bàn giao. Cả 38 vị trí còn chờ thử tại đơn vị.

[Nghiệm thu chuyên môn](professional-acceptance.md) gồm 216 ca cùng sáu tuyến liên thông. Các số này tách riêng khỏi bộ kiểm sổ và giao ca ở dưới.

Ngày 19/12/2026, bản v0.26.0. [Mở ba bài thử](../index.html#acceptance) hoặc [cài và kiểm ngoại tuyến](setup.md). Phạm vi kỹ thuật gồm nhận vai trò, đọc sổ, đối chiếu yêu cầu mô hình và lập nháp bàn giao. Giữ riêng kết quả thử trực tiếp với thư viện, kết quả phát lại và tình huống giả định. Chưa đủ bằng chứng nghiệm thu thực địa để gắn nhãn 1.0.

[Thực hành nghiệp vụ](../index.html#reviews) bổ sung bằng chứng riêng cho từng nghề. Xem [cách chạy lại bằng Hub và CLI](workbench.md). Các dòng cần người xử lý trong mẫu là tình huống có chủ ý.

## 38 vị trí và 76 biên bản

Mỗi vị trí có một câu giới thiệu tiếng Việt, sản phẩm, người kiểm dự kiến và hai sổ riêng, mỗi sổ một dòng. Ngày chốt thử là 07/05/2026. Trong 38 ca đủ hồ sơ, phần kiểm cấu trúc không tìm thấy ngoại lệ. Trong 38 ca chờ, dòng 2 ở trạng thái CHO, quá hạn và thiếu đúng một cột nghiệp vụ. Ba dấu hiệu có thể cùng xuất hiện trên một dòng. Không cộng chúng thành ba việc khác nhau.

- Chọn vị trí, đọc ghi chú rồi mở CSV và biên bản JSON. Trong gói thử, tên tệp bắt đầu bằng mã nghề rồi đến `-pass.csv`, `-hold.csv` hoặc `-review.json`. Một biên bản JSON giữ cả hai ca với mã kết quả riêng. CSV UTF-8 dùng dấu phẩy, ngày ISO. Khi mở bằng bảng tính, chọn nhập dạng văn bản để giữ mã và ngày.
- Luồng tám bước được kiểm trên 304 thẻ. Khi làm thử, người học phải nhập bài trước khi xem phản hồi trên trang. Ghi chú tải về không kèm lời giải. Mã nguồn và gói đầy đủ vẫn chứa tài liệu người kèm. Với MCP, ứng dụng chủ phải gọi bước phản hồi đúng lúc.
- Ngoài hai ca sổ, mỗi nghề còn có ba phép kiểm giao ca mô phỏng. Lần lượt bỏ minh chứng khỏi dòng đủ, gửi sai lần sửa rồi ghi và đọc lại đúng việc chờ. Đã kiểm gửi lại cùng khóa chỉ giữ bản 1, đồng thời dự án thử khác không nhìn thấy ghi chú. [Biên bản 114 phép kiểm](../examples/acceptance/shift-results.json) giữ hai dấu băm CSV theo từng nghề. Mỗi lần chạy dùng kho tạm riêng và dữ liệu giả định.
- Tên người kiểm là chức danh giả định. Không có cá nhân ký, đánh giá đạt nghề hoặc cho phép điều hành thiết bị. Cần đại diện từng nghề kiểm tính phù hợp của dữ liệu, phép tính và cách báo lại trên hồ sơ được phép.

```powershell
& $py -B -m examples.acceptance.roles
& $py -B -m examples.acceptance.roles --full
& $py -B -m examples.acceptance.shifts
& $py -B -m unittest tests.test_hub.HubStdio.test_acceptance_roles_over_stdio
& $py -B -m servers.ledger vn-facility-manager ../acceptance/vn-facility-manager-hold.csv --as-of 2026-05-07
```

Lệnh cuối giả định đã giải nén gói kiểm vào thư mục `acceptance` cạnh mã nguồn. CLI lưu mã kết quả theo dấu băm. Hub cấp mã báo cáo riêng trong kho dự án, cần so số đếm và từng dòng bằng chứng.

## IFC, IDS và BCF

Đã đọc và ghi lại trong bộ nhớ ba mẫu tổng hợp bằng IfcOpenShell 0.8.5. Các mẫu IFC2X3, IFC4 và IFC4X3_ADD2 giữ nguyên lần lượt 11, 24 và 11 khóa IfcRoot. Kiểm cấu trúc bằng thư viện không báo lỗi trên ba mẫu cơ sở. [Biên bản](../examples/acceptance/ifc-results.json) có dấu băm đầu vào và phiên bản thư viện.

Với IfcTester 0.8.5 và XSD IDS cục bộ, quy tắc W01 phát hiện một tường thiếu FireRating và một giá trị rỗng trong 12 tường. Bản thử điền DEMO qua 12 phép kiểm hiện diện. DEMO không chứng minh mức chịu lửa. Tổng cộng 11 tình huống gồm bản đạt, vi phạm, thiếu phạm vi, khác phiên bản, trùng GUID, đầu vào sai và cấu trúc chưa hỗ trợ. Số 0 thể hiện đã đếm, null là chưa đánh giá. Chưa kiểm toàn bộ quy tắc EXPRESS, chuyển phiên bản IFC hoặc bộ ca chuẩn bên ngoài.

- BCF 2.1 có hai nháp mở trong [bộ Navisworks](navis-trial.md). Kiểm tệp và đối chiếu hai chủ đề bằng trình đọc trong repo và bcf-client 0.9.0. Chủ đề tạo mới được dùng lại trong [thử CDE](cde-snapshot.md).
- BCF 3.0 có một chủ đề mở về hai tường W0 và W1 trong `geometry.ifc`. Góc chiếu từ trên và góc phối cảnh cùng chọn đúng hai GUID. Đã kiểm liên kết, tọa độ mét, hướng nhìn và đọc lại bằng bcf-client 0.9.0. Hai hình minh họa trên trang dùng mặt bằng với chiều cao khung 3 m và phối cảnh với góc dọc 50°. Đã so đỉnh hình học trong hệ tọa độ toàn cục bằng IfcOpenShell và kiểm phần nhìn thấy bằng 9.600 tia. Vùng giao đo trên mô hình mẫu là 0,20 × 0,20 × 3 m, tương ứng 0,12 m³. Tệp tải là bản tổng hợp cố định. Lệnh nhận chỉ đọc bản sao của mẫu. Chưa có bộ XSD gốc BCF để đối chiếu, chưa xác minh góc nhìn trên ứng dụng nhận.
- Với [hồ sơ thiết bị CS-FM-1](handover.md), thử trên một cơ sở, ba thiết bị và bảy bảng. Kiểm nhập và xuất lại qua SQLite trong bộ nhớ. Chưa kết nối hệ FM, chưa nghiệm thu định dạng COBie theo hợp đồng cụ thể.

```powershell
& $py -B -m examples.acceptance.ifc
& $py -B -m examples.acceptance.bcf_trial --check-client
& $py -B -m examples.acceptance.bcf_trial --receive ../acceptance/viewpoints.bcf --check-client
& $py -B -m examples.field.navis_trial --check-client
& $py -B -m examples.handover.source
& $py -B -m examples.handover.trial --roundtrip
```

## Kiểm lại môi trường và bản in

Trên Windows x64 đã cài lần lượt nhóm dev và phase1 từ 39 wheel cục bộ có đối chiếu SHA-256 trong môi trường Python tạm mới. Tắt tra cứu chỉ mục. Mỗi bước chạy `pip check`, đối chiếu danh mục, 22 bài kiểm lõi gồm Hub và trang, phát lại ca nghề, FM và CDE. Sau bước phase1 đã trích IFC và đọc BCF bằng thư viện. Không đóng gói thư viện. Xem [ngoại lệ giấy phép](dependencies.md) trước khi xem xét phân phối.

Với bản sao phiếu thử mở bằng Excel desktop, đã so văn bản PDF theo từng trang với 337 ô có nội dung của 4D/5D và 157 ô của bàn giao vận hành sau khi áp dụng định dạng ngày, số, tỷ lệ và giá trị logic. Đây là phép tìm nội dung theo trang, chưa xác nhận từng tọa độ in hoặc chất lượng bản giấy.

Ngay cả khi đặt lại A4 trên bản sao và Excel báo mã giấy 9, PDF trực tiếp trên máy này vẫn là Letter. Lần thử có thêm hai bản A4 cục bộ, chuyển riêng từ PDF Letter bằng pypdf 6.21.4, thêm câu hỏi, dòng ghi chú và số trang bằng ReportLab 4.4.10. Đã đối chiếu nguyên văn từng trang nguồn, đủ 494 ô và xem ảnh kết xuất lại của 12 trang. Hai bản A4 và bảng băm riêng ở `output/pdf/` trên máy thử, ngoài ZIP. Bộ xử lý PDF này chỉ phục vụ kiểm bản in, tách khỏi môi trường Python của Hub.

## Bằng chứng theo từng ứng dụng

| Ứng dụng đã dùng | Bằng chứng gần nhất | Giới hạn |
|---|---|---|
| AutoCAD 2024 và 2025, dwg-mcp 2.6.0 | [Lượt thử trực tiếp trước](field.md) trên hai bản thử riêng. Chu vi 15.600 mm, diện tích 14,4 m² mỗi hình chữ nhật | Bản vẽ thử chưa lưu tại lần ghi nhận. Đợt này chỉ phát lại |
| Revit 2024.3, rvt-mcp 2.5.2 | [Lượt trước trên mô hình riêng](revit-bbs.md), hai bản đã lưu và đọc lại. 11 và 13 thanh, 32,813 và 35,738 kg | Lần này không gọi Revit hoặc cầu nối. Không suy ra phiên đang mở, quyền, số liệu thực địa hoặc khả năng gia công |
| Navisworks Manage | [Bản thử](verify-navis.md) kiểm bằng đầu kết nối giả và báo cáo mô phỏng | Chưa mở Manage, NWF hoặc phép kiểm thật. Chưa xác nhận trên máy người nhận |
| Excel Microsoft 365 16.0 build 20625 | Mở bản sao chỉ đọc và xuất PDF cục bộ. Phiếu 4D/5D bốn trang, phiếu tài sản tám trang | Mẫu đặt A4, PDF trực tiếp ra Letter. Bản A4 chuyển khổ riêng. Chưa in giấy |
| Chrome 159.0.8154.107 và Playwright 1.67.0-alpha-2026-12-17 | Mở HTML trực tiếp từ máy, tắt mạng, kiểm giao diện từ 320 đến 1.280 px và tệp tải | Giả lập kích thước cửa sổ, chưa thử điện thoại hoặc trình duyệt khác |
| Python 3.13.17, Node 24.22.3, .NET SDK 10.0.405 | Hub stdio, đọc nguồn theo mã, kiểm giao thức, hai kết nối mô phỏng net48 và net8 | Không chứng minh cài đặt hoặc chạy add-in trong Autodesk |
| CDE, BCF API và hệ vận hành | Máy chủ HTTP thử riêng chỉ nhận GET, bản trích, bộ đọc BCF, SQLite trong bộ nhớ | Chưa có đích của nhà cung cấp. Không gửi hoặc xác nhận giao dịch thật |

## Việc còn cần bên tiếp nhận

Đối chiếu danh sách yêu cầu và đơn vị của dự án, chọn bản sao cùng lần sửa, ghi người kiểm, nguồn, thời điểm và kết luận cho cả ca đạt và ca lỗi. Cần quyền đọc đúng môi trường thử với NWF, trình xem BCF, kho CDE và hệ FM thử. Mọi ghi hoặc nhập lên hệ ngoài cần phạm vi riêng. Các bước này chưa được thực hiện. [Kiểm kê thư viện](dependencies.md) cũng nêu phần thiếu văn bản giấy phép cần giải quyết trước quyết định phân phối.
