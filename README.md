# Construction Skills · v0.36.0

[Chuyển từ 0.35.0 sang 0.36.0](docs/release.md#migrate-036) · Kiểm lại định dạng số, khoảng cách nối thép, phiên bản add-in và mã nghề trước khi dùng lại dữ liệu cũ.

Phạm vi chính là công trình dân dụng có kết cấu bê tông cốt thép. Các quy trình mẫu chưa bao quát cầu đường, hạ tầng kỹ thuật hay công trình công nghiệp.

Gói `vn-nhan-viec.zip` gồm 38 hướng dẫn nghề, 11 phụ lục tổ thợ, 54 hướng dẫn nghiệp vụ và nội dung chung của 5 skill nhận việc. Xem [chỉ mục căn cứ cần xác minh](docs/standards-starter.md) và [cách nhập bảng ngay trong hội thoại](docs/workbench-input.md#nhập-bảng-qua-hội-thoại).

<!-- CURRENT-REVIEWS -->
[Đối chiếu hồ sơ qua các lần sửa](docs/assignments.md) · 36 đầu việc, 144 ca bổ sung, 360 ca theo nghề. Chỉ dùng hồ sơ giả định khi thử trên trang.
[Báo cáo đối chứng v0.36.0](docs/acceptance-35.md) · [Sổ Excel](examples/workbench/assurance-results.xlsx) · [Kết quả JSON](examples/workbench/assurance-results.json)

Đã kiểm 108 câu giao việc, 324 tình huống thiếu điều kiện và 12 tuyến bàn giao. Chạy lại bằng `python -B -m examples.workbench.assurance --verify`. Cả 38 vị trí còn chờ thử trực tiếp tại đơn vị.
<!-- /CURRENT-REVIEWS -->

[Nhập nhóm bảng](docs/workbench-manifest.md) · [Tra căn cứ theo yêu cầu](docs/standards-matrix.md) · [Nhận việc theo nghề](docs/assignment-routing.md)

[8 tình huống sai nguồn và chuyển kỳ](docs/evidence.md) · [216 ca và sáu tuyến gốc](docs/professional-acceptance.md) · [Danh mục theo 38 vị trí](docs/vi-roles.md)

[Thực hành theo nghề](index.html#reviews) · Chọn công việc, xem cách bắt đầu, tải nguồn JSON, CSV hoặc Excel và [chạy lại trên máy](docs/workbench.md).

[Kiểm hồ sơ trước khi bàn giao](index.html#acceptance) với 38 vị trí, 76 dòng sổ, 114 phép kiểm giao ca và ba thiết bị IFC. Xem [kết quả từng ứng dụng](docs/acceptance.md), [quy tắc COBie và FM](docs/handover.md), [kiểm cài đặt](docs/setup.md) và [kiểm kê giấy phép](docs/dependencies.md). Các bộ thử dùng hồ sơ tổng hợp hoặc bản trích thử. Còn các bước xác minh trực tiếp trước 1.0.

[Thử tám tình huống giao nộp CDE](index.html#cde). Kiểm quyền và phiên bản khi chia sẻ IFC, đối chiếu biên nhận khi tạo chủ đề BCF, nhận ra mã gửi trùng và kết quả chưa rõ. [Hướng dẫn đọc bản chụp](docs/cde-snapshot.md) bằng `cde_reconcile_delivery`. Chỉ có môi trường giả lập cục bộ. Chưa xác minh nhà cung cấp CDE.

[So tiến độ và chi phí hai lần sửa](index.html#link4d) bằng bốn nguồn mẫu. Kiểm cách chia 12 m³ cho hai công việc, tra lịch nghỉ, báo giá và phần lệch của từng mã BOQ. Tải CSV, Excel và JSON để [đối soát độc lập](docs/link-4d5d.md) với `bim_link_4d5d`.

[Đối chiếu va chạm Navisworks](index.html#navis) bằng ba tình huống mô phỏng. Tải bảng kiểm và báo cáo JSON, thử mở lại hai nháp BCF 2.1. [Cách kiểm ngoại tuyến](docs/navis-trial.md) · [Hợp đồng đọc và phần chờ thử trên Manage](docs/verify-navis.md).

[Đối chiếu cây tồn và chi phí cắt](index.html#stock) với hai bản BBS và sổ kho giả định. So dùng tồn, mua toàn bộ và thiếu giá. Tải Excel, CSV từng cây hoặc JSON để kiểm bằng `bbs_stock_review`. [Hướng dẫn QS và thủ kho](docs/bbs-stock.md).

[Thực hành QS trên hai bản thép](index.html#bbs) từ dữ liệu thử đã trích. Tự tính chênh lệch, tra dòng nguồn theo Mark và đối chiếu sổ mẫu sau khi làm thử. Chạy `python -m examples.lots.bbs_review` để kiểm độc lập dữ liệu mẫu. [Cách kiểm cặp bản trích](docs/bbs-handover.md) · [Tái lập các gói ZIP](docs/release.md).

[Lập bảng thống kê thép BBS](index.html#bbs) theo số đo RevitBridge trên hai tệp RVT thử nghiệm. Chọn từng Mark để xem đường tim, cung uốn và móc. So bảng A, B rồi tải sơ đồ, Excel, CSV và bản trích. [Kiểm chứng và giới hạn](docs/revit-bbs.md) · [Bàn giao cho QS](docs/bbs-handover.md).

[Bóc tách kết cấu BTCT trên RevitBridge](index.html#concrete) từ sáu cấu kiện và bốn thanh thẳng trong mô hình thử. Chọn phương án A hoặc B, kiểm tra từng Mark và tải bảng tính bảy trang. [Xem điều kiện áp dụng](docs/revit-concrete.md).

[Đối chiếu tường có cửa và lỗ mở](index.html#lot) theo số đo Revit 2024.3. So sánh ba quy tắc trừ lỗ mở BOQ, xem sơ đồ từng ô và tải Excel, JSON. [Chi tiết thử nghiệm](docs/revit-openings.md).

[Thử 4D/5D trên RevitBridge](docs/revit-lot.md) với hai tường tạm. Kiểm chéo Area và Volume, ghép mã công việc và BOQ, đối chiếu sau hoàn tác. [Tải Excel và dữ liệu kiểm chứng](index.html#lot).

[Đối chiếu khối lượng, tiến độ và chi phí công tác xây tường (4D/5D)](index.html#lot) giữa QS, QA/QC và tiến độ. Chọn một trong ba tình huống để xem khối lượng, mã WBS, đơn giá BOQ, người phụ trách và tải Excel, JSON. [Hướng dẫn kiểm lại một lô](docs/wall-lot.md).

[Xem năm lỗi đã sửa và dữ liệu kiểm thử](index.html#release061). Bản 0.6.1 chặn chuyển khối lượng tường khi dữ liệu hình học mâu thuẫn, hỗ trợ LINE nguyên bản từ AutoCADBridge, sửa so sánh ngay ngưỡng dung sai, nhận GUID khác kiểu chữ và phân biệt kiểm tham số với đo kích thước tường. [Chạy lại các ca kiểm tra](docs/field.md).

**[Mở trang nhận việc](index.html)** và nhập nghề của bạn, chẳng hạn “Tôi vừa làm QS thầu phụ”. Trang giúp chọn đầu việc đầu tiên, lấy hướng dẫn để dùng trong chat và tải bộ `vn-nhan-viec.zip`. Nếu đang xem mã nguồn trên GitHub, tải dự án về máy rồi mở `index.html` bằng trình duyệt.

Có **97 skill tiếng Việt** gồm [38 vị trí xây dựng](docs/vi-roles.md), [5 quy trình nhận việc](docs/onboarding.md), 13 skill phần mềm và thực hành ban đầu cùng 41 hướng dẫn nghiệp vụ bổ sung. Xem [lệnh và nguồn dữ liệu](docs/workbench.md).

## Kiểm chứng cầu nối

[Xem ảnh và kết quả trên máy thử](index.html#field) hoặc [đọc quy trình](docs/field.md). AutoCAD 2024 và 2025 đã khép kín bốn LINE. Revit 2024.3 đã đo hai tường rồi hoàn tác. Navisworks đã kiểm tra biên dịch và dữ liệu mô phỏng, đang chờ thử trong Manage. Dùng `python -m examples.field.replay` để tính lại từ bản trích công khai.

## Từ bản trích đến sản phẩm đầu tiên

[Mở sáu ví dụ A–F](index.html#workflows) để tải shopdrawing DXF, đề xuất Family và sheet Revit, vấn đề BCF, BOQ tường, hồ sơ nghiệm thu hoặc tiến độ ngắn hạn. Mỗi ví dụ có đầu vào JSON, kết quả để đối chiếu và hướng dẫn thực hiện với Hub. Dữ liệu mẫu là giả định.

## Làm việc và giao ca

Nói “Tôi là BIM Modeler mới nhận việc” để mở [phiếu kiểm sáu bước](docs/bim-modeler.md). Trong [sổ tay ngoại tuyến](index.html#choose), chọn **BIM Modeler**, đánh dấu căn cứ đã nhận rồi lưu thẻ JSON để mang sang ca sau.

Với Hub, [điều phối công việc](docs/work-router.md) chọn bước tiếp theo dựa vào vị trí, nhiệm vụ, nguồn và các công cụ thật mà ứng dụng AI thấy. Khi người dùng yêu cầu lưu, [nhật ký dự án](docs/project-memory.md) ghi việc đã làm, phần chờ kiểm và lần sửa. Mở lại cùng kho và dự án để nói “Tiếp tục công việc hôm qua”.

Hai công cụ kiểm tra [layer AutoCAD](skills/live-autocad/references/layer-review.md) và [tham số Revit](skills/live-revit/references/parameter-review.md) nhận bản trích cùng quy tắc do dự án cung cấp. Kiểm tra số dòng đã đối chiếu, số bỏ qua và từng trang phát hiện trước khi kết luận.

Xem [phân công và nghiệm thu](COORDINATION.md) để tiếp tục phát triển theo các phiên song song.

## Dùng với MCP

Trong môi trường Python 3.13 riêng, chạy từ thư mục gốc. Lệnh cuối khởi động Hub cục bộ qua stdio ở chế độ chỉ đọc, chờ yêu cầu từ ứng dụng MCP.

```shell
python -m pip install -r requirements-phase1.txt
python -m servers.hub --project demo --mode read_only
```

Host dùng `onboarding_start` để nhận diện nghề và `onboarding_step` để hướng dẫn từng bước. Xem [cách kết nối và kiểm thử](docs/mcp-wire.md), [ví dụ IFC, IDS, BCF và DXF](docs/file-workers.md) hoặc [tiến độ, khối lượng và chi phí](docs/tables.md).

## Dùng với Revit, AutoCAD và Navisworks

Nếu ứng dụng AI đã có **RevitBridge** hoặc **AutoCADBridge**, dùng ngay [skill Revit](skills/live-revit/SKILL.md) hoặc [skill AutoCAD](skills/live-autocad/SKILL.md). Gói `vn-nhan-viec.zip` cũng chứa cả hai hướng dẫn. AI xác minh đúng phiên và tài liệu, gọi công cụ sẵn có rồi đối chiếu kết quả. Nhánh trực tiếp không yêu cầu add-in Construction Skills hay mã `plan_hash`. Các giới hạn và xác nhận của công cụ đang dùng vẫn có hiệu lực.

Với **AutoCAD 2024 và 2025**, xem [cài plugin đúng năm và thử trên bản trắng](docs/phase2.md#autocadbridge-trên-autocad-2024-và-2025). Trang chính có ảnh kết quả thực tế và yêu cầu mẫu để kiểm tra lớp, đoạn thẳng và đường tròn qua AutoCADBridge.

Khi cần Navisworks hoặc dự án chọn add-in của Construction Skills, xem [nhánh Hub trong hướng dẫn Phase 2](docs/phase2.md). Trang HTML chạy cục bộ để tra cứu và tạo cấu hình.

Bản này phục vụ một tài khoản cục bộ. Mọi thay đổi qua Hub cần duyệt kế hoạch và xác nhận tại ứng dụng. Chưa tự hoàn tác thay đổi trong Autodesk hoặc phát hành lên CDE. Xem [kiến trúc và lộ trình](docs/MASTER-BLUEPRINT.md).

[Đóng góp](CONTRIBUTING.md) · [Bảo mật](SECURITY.md) · [Giấy phép MIT](LICENSE)
