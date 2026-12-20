# Điều phối Construction Skills

Một phiên điều phối quản lý phạm vi, hợp nhất thay đổi, xác minh và đóng gói. Mỗi phiên triển khai giữ quyền sửa một nhóm tệp riêng. Trao đổi qua mã công việc và hợp đồng hàm để tránh ghi đè trong thư mục chung.

<a id="review-6"></a>
## 20/12/2026 · Vòng 6 trên v0.36.0

Bốn phiên làm việc. Coordinator giữ báo cáo và kiểm tích hợp. Ba phiên độc lập xử lý chuỗi khối lượng, bảng bóc tách và BOQ, kiểm chuyển đổi trên hai kho thử. Đã sửa hai mục và dừng rà mã theo quyết định chủ repo. Chưa phát hành.

- [Khối lượng](docs/tables.md#migrate-quantity) · Chặn `01.250`, `012.500` và `0300.000` trên các đường QS, phân bổ, tính giá và nhập lại. Nhóm thương mại vẫn tách riêng dòng sai. Dùng mô-đun của v0.35.0 và bản trước vòng 5 để ghi hai kho thử. Tính lại một dòng 12,375 m² từ nguồn cho 3.712.500 đồng trên cả hai kho. Mẫu hai dòng xuất rồi nhập bản sao qua CLI cho 5.962.500 đồng ở cả hai cách khai báo. Mã và nội dung cũ giữ nguyên.
- [Báo cáo](docs/openbim.md) · Tác vụ hết hạn, khác chế độ hoặc có hai số đếm bằng nhau đều không chứng minh đủ dòng. Kiểm lại trên kho thử ghi bằng mã v0.35.0. Báo cáo 100 và 5.355 dòng thiếu dấu đều bị chặn khi tạo BCF. Báo cáo mới 100 dòng tạo được bản nháp trong kho thử.
- Python đầy đủ đạt 2.038/2.038, tối thiểu đạt 1.899, bỏ qua 139 do thiếu thư viện tùy chọn. Nhóm kiểm liên quan đạt 138/138 sau khi cập nhật kiểm dấu trong mô phỏng Navisworks. Ruff 0.14.10 và 11/11 bộ trình duyệt đạt. Đã kiểm 6 thông điệp, 124 đặc tả và 97 skill. Dữ liệu giả và bản trích, chưa thử ứng dụng thật hoặc hồ sơ công trình. Không thay add-in hoặc ghi CDE.

<a id="review-5"></a>
## 20/12/2026 · Vòng 5 trên v0.36.0

Bốn phiên cùng làm việc. Coordinator giữ báo cáo, tích hợp và nghiệm thu. Ba phiên độc lập phụ trách khối lượng và CSI, thông báo nghiệp vụ, cùng phần cầu nối. Đã xử lý ba mục, chờ kiểm lại. Không thay đổi phiên bản hay phát hành.

- [Số liệu](docs/tables.md) · Bản sao khối lượng và BOQ sửa tay mất dấu cục bộ. Kiểm qua Hub với `300.000` chưa xác minh thì không tạo kết quả. Sau khi khai rõ cách dùng dấu, hai cách ghi cho hai tổng tương ứng, mẫu gốc vẫn 6.000.000 đồng. Đối chiếu 12 cách viết trên cùng mẫu QS. Kiểm riêng dung sai CSI, vị trí sáu trường trong RFI, nhật ký và bảo trì cùng thông báo dấu ngăn nghìn của CSV.
- [Biên nhận](docs/native-bridges.md) · 64 chỗ thi hành chỉ dành cho yêu cầu đã qua xác nhận và kiểm tra cuối. Thử 64 mã riêng bị từ chối vì tài liệu đổi và 64 mã quá hạn. Kế hoạch hợp lệ tiếp theo vẫn chạy trong tiến trình thử. Smoke đạt 8/8 trên .NET Framework 4.8 và .NET 8, gồm đọc phiên bản DLL của bộ thử. Python kiểm giao thức trên cả ba tài liệu. Chưa thử ứng dụng Autodesk, chưa dựng hoặc cài add-in thật.
- [Báo cáo](docs/openbim.md) · Hai lệnh cho cùng kết quả khi mô phỏng kho thiếu dấu có 100 dòng thiếu tệp kèm và 25.000 trên 30.000 dòng. Kiểm thêm kho thử ghi bằng mã lưu v0.35.0 với dữ liệu giả. Báo cáo 5.355 dòng sát 16 MiB vẫn chưa rõ phạm vi. Hai đường dẫn tới báo cáo đều dừng trước khi tạo đề xuất BCF.
- Python đầy đủ đạt 2.032/2.032, môi trường tối thiểu đạt 1.893, bỏ qua 139 do thiếu thư viện tùy chọn. Nhóm tích hợp riêng đạt 201/201. Ruff 0.14.10 và 11/11 bộ trình duyệt đạt. Giao thức khớp 6 thông điệp, 124 đặc tả và 97 skill. Đã phát lại 360 ca của 36 hồ sơ, kiểm 76 ca nhận việc và 114 tình huống giao ca cho 38 vị trí. Chưa thử trên ETABS, Excel hoặc hồ sơ công trình. Giữ nguyên các điều kiện thử thực địa.

<a id="review-4"></a>
## 20/12/2026 · Vòng 4 trên v0.36.0

Bốn phiên cùng làm ngoại tuyến. Coordinator giữ phần khối lượng thương mại, dữ liệu báo cáo, tích hợp và nghiệm thu. Ba phiên độc lập phụ trách nhập số và CSI, cầu nối, chọn nghề và gói nhận việc. Đã sửa năm mục, chờ kiểm lại. Chưa phát hành.

- [Nhập số](docs/workbench-input.md) · CLI, bản kê và bảng dán chặn cột khối lượng khai kiểu văn bản. Kiểm một CSV có `300.000` và `6`. Trước khi khai dấu, dừng ở cột `quantity`. Khi khai dấu chấm ngăn nghìn, tổng có chứng từ là 300.006 m³. Khi khai dấu chấm thập phân, tổng là 306 m³. Hai trường hợp vẫn chờ đối chiếu lũy kế. Với JSON nhập tay, chặn chuỗi mơ hồ ở chín đường tính, kiểm cả ngưỡng trừ lỗ mở và lượng phân bổ khi tính giá. Dự toán nhập lại và dung sai CSI phải qua bước kiểm số.
- [Báo cáo](docs/openbim.md) · Trên kho thử đã bỏ dấu, cả hai lệnh trả chưa rõ khi lưu 25.000 dòng hoặc sát 16 MiB. Kiểm riêng kho mới đủ đúng trần. Thiếu bằng chứng về phạm vi thì dừng trước khi lập BCF.
- [Nhận việc](docs/vi-roles.md) · 456 lượt đối chiếu Python và JavaScript. ZIP 160 tệp có bảng nguồn kèm tám liên kết bên ngoài. Kiểm đủ 162 liên kết nội bộ. Bộ nhận việc có 38 vị trí, 11 tổ, 76 ca, 304 bước, 114 phép kiểm giao ca. Bộ đối chứng riêng gồm 36 hồ sơ với 360 ca, 108 câu và 324 tình huống dừng. BBS phát lại A và B lần lượt 11 và 13 thanh.
- Python đầy đủ đạt 2.020/2.020. Môi trường tối thiểu đạt 1.881, bỏ qua 139 do thiếu thư viện tùy chọn. Ruff 0.14.10 và 11/11 bộ trình duyệt đạt. Kiểm giao thức với 6 thông điệp, 124 đặc tả và 97 skill.
- [Cầu nối](docs/native-bridges.md) · Smoke đạt 7/7 trên .NET Framework 4.8 và .NET 8. Kiểm dùng lại một mã, tra từ chối lúc bận, chạm hạn mức, hết hạn và đọc phiên bản DLL của bộ thử. Mã đã hết hạn trước khi tới cầu nối không có biên nhận. Chưa thử Autodesk, ETABS, Excel hoặc hồ sơ thật. Dùng bản trích, dữ liệu giả định và XLSX do openpyxl tạo. Không cài add-in, ghi CDE hoặc thay gói trước rà soát.

<a id="review-3"></a>
## 20/12/2026 · Vòng 3 và chuyển sang v0.36.0

Coordinator tích hợp báo cáo IFC, quản lý bản dán tại máy và [chuyển đổi](docs/release.md#migrate-036). Ba phiên độc lập giữ phần đọc số, phần nghề và tổ, phần cầu nối và BBS. Dùng dữ liệu giả định và bản trích. Không phát hành hoặc ghi đè gói trước rà soát.

- [Bảng số](docs/tables.md) · Tái hiện đơn giá và khối lượng mơ hồ qua CLI. Hai lỗi chỉ đúng ô D2 và E2, không trả tổng. Khi đã khai cách ghi số, mẫu vẫn cho 6.000.000 đồng. [Nhập bảng](docs/workbench-input.md) giữ kiểu ô và có lệnh trả lại hạn mức theo mã cùng SHA-256.
- [Nhận việc](skills/vn-role-start/SKILL.md) · Kiểm 38 vị trí, 11 tổ, 76 dòng, 304 bước và 114 tình huống giao ca. Đã phát lại 360 ca, 108 câu, 324 tình huống dừng và 12 tuyến trên bộ 36 hồ sơ đối chứng. Tám vị trí mới có ca nhận việc riêng.
- [Báo cáo IFC](docs/openbim.md) · Đọc lại 500 trang trên bản sao của hai kho thử vòng 2. Tổng lần lượt 400.000 và 500.025 dòng, mỗi báo cáo lưu 25.000 dòng. SHA-256 của phần lưu khớp. [BBS](docs/revit-bbs.md) trả khoảng cách đo, mẫu A và B đều 51 mm.
- Python đầy đủ đạt 2.006/2.006. Môi trường tối thiểu đạt 1.868, bỏ qua 138 do thiếu thư viện tùy chọn. Ruff 0.14.10 đạt. Kiểm giao thức với 6 thông điệp, 124 đặc tả, 97 skill. Trang ngoại tuyến đạt 11/11 bộ kiểm trình duyệt.
- Smoke 5/5 trong tiến trình thử .NET Framework 4.8 và .NET 8. Chưa thử trên ứng dụng thật, chưa cài add-in, chưa kiểm hồ sơ công trình hay CI từ xa. Giữ các điều kiện nghiệm thu thực địa trong [lộ trình](ROADMAP.md).

<a id="review-2"></a>
## 20/12/2026 · Vòng 2 sau v0.35.0

Một Coordinator giữ mã dùng chung và nghiệm thu. Ba phiên độc lập xử lý nhập bảng và IFC, cầu nối và BBS, nội dung nghề và căn cứ. Giữ phiên bản Hub, không thay bộ cài hoặc gói phát hành trước rà soát.

- [Chọn nghề và tổ](docs/work-router.md) · 38 vị trí, 11 phụ lục, 97 skill. Đối chiếu 76 dòng sổ, 114 phép thử giao ca và 304 bước hướng dẫn. Phát lại 44 mẫu theo mã, gồm 38 nghề và 6 tổ có lệnh cũ. Giữ riêng 360 ca chuyên môn của 36 hồ sơ R01–R36, 108 câu và 324 tình huống dừng.
- [Nhập bảng](docs/workbench-input.md) · Kiểm cả dán bảng và CLI. Chặn dấu phân nhóm ở số nguyên, khóa VND và yêu cầu làm rõ số thập phân mơ hồ. Gộp bản dán trùng, giới hạn theo dự án và chỉ rõ vị trí lỗi.
- [Báo cáo IFC](docs/openbim.md) · Dữ liệu IFC4 tự tạo chạy qua thư viện và hàng đợi. Kiểm đủ 500.025 lỗi và 400.000 tường trong hai ca riêng, mỗi báo cáo đọc lại 25.000 dòng. Sửa lỗi khóa SQLite khi gia hạn công việc trong lúc quét.
- [Cầu nối](docs/native-bridges.md) · Smoke trên .NET Framework 4.8 và .NET 8 ở tiến trình riêng. Chủ repo tự dựng và cài lại add-in 0.4.0 dùng giao thức 2. [BBS](docs/revit-bbs.md) kiểm khoảng cách hai tim theo đầu vào của người thiết kế.
- Chờ nghiệm thu thực địa. Không thao tác Revit, AutoCAD, Navisworks hoặc ETABS, không ghi CDE và không dùng hồ sơ thật.

Kết quả kiểm cục bộ sau tích hợp

- Python đầy đủ đạt 1.972/1.972 bài. Môi trường thư viện tối thiểu chạy cùng danh sách và bỏ qua 135 bài do thiếu thư viện tùy chọn. Ruff đạt. Bộ kiểm giao thức đọc 6 thông điệp, 124 đặc tả và 97 skill.
- Chrome ngoại tuyến đạt 11/11 bài, gồm 345 lượt tải phần thực hành, 327 lượt tải qua các lần sửa, 132 lượt tải nghiệm thu và 190 ghi chú khớp từng byte. Kiểm ảnh ở màn hình 1.440 px. PNG đầu trang 390.865 byte, minh họa CAD 390.496 byte. Trang 18.282.004 byte.
- ZIP hướng dẫn có 159 tệp. So với `0bed939`, sáu CSV cũ giống từng byte, cấu trúc vào và ra của các lệnh tổ giữ nguyên. Gói nghiệm thu có 129 tệp, gồm 15 tệp chung và ba tệp mỗi vị trí. Gói nguồn dùng danh sách 1.360 tệp. Không thêm bản thử vào `dist`.
- `python -B native/Smoke/check.py` đạt 4/4. Kiểm gỡ chốt hết hạn trên bản sao tạm làm ca thử thất bại đúng mong đợi. Không suy ra trạng thái add-in đã cài trên máy.

<a id="review-1"></a>
## 20/12/2026 · Rà soát sau v0.35.0

Làm việc trên bản Git cục bộ bắt đầu ở `0bed939`. Đợt này bổ sung nhập bảng qua MCP và tra lại biên nhận, sửa phép kiểm nối thép xiên, cách tính hao cắt, báo cáo IFC lớn và danh mục tài liệu theo nghề. Xem [cách nhập bảng](docs/workbench-input.md), [quy tắc cắt](docs/bbs-stock.md), [cầu nối](docs/native-bridges.md) và [chỉ mục cần xác minh](docs/standards-starter.md).

Nguồn hướng dẫn và gói thử dùng [lớp công bố](publish/library.py). Lệnh được đăng ký theo [nhóm nghiệp vụ](servers/operations/). Các gói cũ trong `dist/` giữ nguyên. Tám đề xuất về thử thực tế, đối tượng sử dụng, chức danh và cách quản lý trang trong Git chờ chủ repo. Phần kiểm cầu nối dùng tiến trình Smoke riêng, không thao tác phiên Autodesk.

<a id="ui-pro"></a>
## 19/12/2026 · Trang nhận việc sau v0.35.0

Đã cài [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) trong thư mục skill cá nhân của Codex. Thư viện 95 skill xây dựng giữ nguyên. [Trang gốc](index.html) dùng hình minh họa công trường, biểu tượng nghề bằng SVG và bảng màu sáng, tối. Các tệp nguồn chính nằm trong `templates/` gồm `guide.html.in`, `guide.css`, `preferences.css`, `guide.js` và `en-markup.json`. Bộ dựng trang và danh sách tệp đóng gói dùng `construction-hero-v2.png`. Giữ lại ảnh cũ trên máy.

- Ô nhập gợi ý vị trí theo tên và mô tả ngắn bằng hai ngôn ngữ. Khi chưa chọn một gợi ý, câu mô tả vẫn đi qua bộ định tuyến cũ. Đã sửa lỗi các nút ví dụ và bộ lọc che danh sách, bổ sung kiểm vùng bấm, phím mũi tên, Enter, Escape và câu có nhiều cách hiểu trong `tests/navigation_page.cjs`.
- Trên Chrome ngoại tuyến, kiểm 36 nghề, so ZIP với CLI và đối chiếu hai ảnh AutoCAD tải về với tệp gốc. Kiểm 10 mục thực hành ở 10 chiều rộng, 288 bước tiếng Anh, ba tùy chọn màu và chuyển ngôn ngữ ở 12 chiều rộng. Kiểm riêng trang đầu từ 320 đến 1.920 px với thao tác chạm mô phỏng. Bộ `acceptance_page.cjs` tải 126 tệp ở 7 chiều rộng. Lệnh `python -B -m examples.workbench.assurance --verify` phát lại đủ 360 ca giả định.
- Đạt 17 bài Python về trang, định tuyến và tái lập gói ở thư mục tạm. Máy khách Node đọc đủ 95 skill từ Hub. Đã kiểm 180 tệp hướng dẫn theo từng byte, mở lại 36 thẻ và kiểm CSV nháp. Các bộ kiểm trình duyệt đã đối chiếu 327 lượt tải theo lần sửa, 329 lượt tải bài tập và 8 lượt tải đối chứng.
- Đã dựng lại trang từ nguồn và so từng byte với `index.html`. Gói trong `dist/v0.35.0/` giữ nguyên. Chưa thử trên điện thoại thật hoặc tại công trình. Không thao tác Autodesk, thay nghiệp vụ hay phát hành phiên bản mới.

<a id="check-35"></a>
## 19/12/2026 · v0.35.0 · Đối chứng 36 vị trí và 12 tuyến bàn giao

Hoàn thành các mốc v0.27.0–v0.35.0 trong phạm vi ngoại tuyến. [Đối chứng](docs/acceptance-35.md) gồm 216 ca gốc và 144 ca bổ sung, 108 câu giao việc, 324 tình huống dừng, sáu tuyến gốc và sáu tuyến biến đổi. Người nhận kiểm lại 23 chỉ tiêu thay đổi và 30 chỉ tiêu giữ nguyên. [Sổ sáu trang](examples/workbench/assurance-results.xlsx) để trống bằng chứng thực tế của cả 36 vị trí.

- **Tích hợp** · 36 vị trí, 95 skill và 122 đặc tả. 100 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 48 mẫu chính của 48 lệnh nghiệp vụ có 317 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Đã chạy lại 1.914 bài kiểm Python và kiểm giao thức trên 95 skill. Trang Việt và Anh qua 144 trạng thái hồ sơ, 327 lượt tải theo lần sửa, 329 lượt tải bài tập và 8 lượt tải đối chứng. Mở lại 108 gói JSON từ trình duyệt, giữ nguyên cách ghi số khi kiểm SHA-256. Kiểm thêm 108 tình huống đổi mã dự án trong kho giả lập. Tách phần chưa xác minh vị trí thiết bị khỏi kết quả so tệp IFC. Chi tiết ở [bảng kiểm chín mốc](#checks-27-35).
- **Gói máy cục bộ** · `dist/v0.35.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Phát lại bằng `python -B -m examples.workbench.assurance --verify`. Để thử tại đơn vị, sao chép riêng trang **Thử tại đơn vị** trong [sổ đối chứng](examples/workbench/assurance-results.xlsx). Mỗi nghề cần hồ sơ được phép dùng gồm hai lần sửa, một lỗi, đối chứng độc lập và xác nhận của người nhận. Chưa xác nhận trên các ứng dụng đích hoặc công trình thật.

<a id="checks-27-35"></a>
### Kiểm lại các gói v0.27.0 đến v0.35.0

Một Coordinator và tối đa ba phiên hỗ trợ cùng lúc theo giới hạn môi trường. Các nhóm xử lý độc lập hợp đồng nghiệp vụ, dữ liệu mẫu và ca chặn. Coordinator giữ danh mục, quyền, trang, tài liệu và gói phân phối. Sau khi ghép từng nhóm, kiểm chéo mã và chạy lại từ thư mục giải nén mới. Không kết nối Autodesk.

| Bản cục bộ | Bài Python | Bài .NET mô phỏng | Lượt tải bài tập | Lượt tải hồ sơ qua các lần sửa |
|---|---:|---:|---:|---:|
| v0.27.0 | 1.616 | 2 | 278 | — |
| v0.28.0 | 1.659 | 2 | 293 | — |
| v0.29.0 | 1.693 | 2 | 297 | 36 |
| v0.30.0 | 1.726 | 2 | 305 | 84 |
| v0.31.0 | 1.764 | 2 | 313 | 174 |
| v0.32.0 | 1.800 | 2 | 321 | 228 |
| v0.33.0 | 1.834 | 2 | 329 | 282 |
| v0.34.0 | 1.867 | 2 | 329 | 327 |
| v0.35.0 | 1.914 | 2 | 329 | 327 |

Bảng ghi các bộ kiểm riêng, không cộng vào 360 ca nghiệp vụ. Trang v0.35.0 có thêm 60 lượt kiểm giao diện và 8 lượt tải ở mục bàn giao. Khi tiếp quản, có thể tái lập các cột bằng `python -B -m unittest discover -s tests`, `python -B native/Smoke/check.py` trên Windows và hai kịch bản trình duyệt `tests/workbench_page.cjs`, `tests/assignments_page.cjs`. Kịch bản thứ hai có từ v0.29.0. Dùng trang của chính bản cần kiểm.

- **Đối chiếu tệp tải** · Tệp R23 từng bị từ chối vì trình duyệt viết `1.0` thành `1`. Đã sửa nguồn dựng trang để bảo toàn cách ghi số và thứ tự khóa của CLI. Kiểm trực tiếp từng byte thay vì chỉ so dữ liệu đã đọc thành đối tượng. Lỗi ảnh hưởng đến đầu vào từ v0.30.0. Các bản v0.27.0–v0.29.0 cũng được cập nhật để giữ nguyên JSON đầu ra. Mỗi bản được dựng từ chính ZIP trước sửa. Sáu gói thực hành chuyên đề mỗi bản có SHA-256 không đổi. Bản tạm được giữ riêng ngoài `dist`.
- **Bộ chứng từ** · Kiểm mã nguồn, ngày chốt, quyền đọc, phạm vi từng dòng, đơn vị trên các cột sản lượng và lịch sử lần sửa. So lại nguồn tải của 36 nghề × 3 bộ, mở 324 kết quả JSON, CSV và Excel. Chỉ tính thêm một ca trả và nhận lại cho mỗi nghề.
- **Rà chéo nghiệp vụ** · R02 giữ các dòng tranh chấp sổ nhật ký và phân biệt giờ xác nhận bản vẽ. R03 kiểm thời điểm viện dẫn phiếu thay thế. R16 giữ số tiền thực chi và cảnh báo vượt riêng từng dòng hóa đơn. R32 đối chiếu từng lần gửi. R31 để trống số thiết bị đổi phòng ngoài phạm vi đọc mẫu. Với thiết kế, đối chiếu số đo và SHA-256 trên bảy trang tính và sáu bản PDF giả định.
- **Điều kiện còn chờ** · Cần hai lần sửa, một tình huống thiếu hoặc sai, phép tính độc lập và người nhận xác nhận cho mỗi vị trí. Không lưu thông tin thật trong báo cáo công khai. Không dùng kết quả thử ngoại tuyến làm xác nhận kết cấu, pháp lý, an toàn hoặc phê duyệt hồ sơ.

<!-- end-check -->

<a id="check-34"></a>
## 19/12/2026 · v0.34.0 · Từ yêu cầu BIM đến hồ sơ giao nhận và chuyển ca

Đã ghép [R31–R35](docs/delivery-chain.md) và đủ 36 vị trí với 144 ca mới. Kiểm riêng phạm vi 7 trong 12 tường. Mức đầy đủ dữ liệu thiết bị 47/50 → 48/50. Phiên bản P01 V03 làm đổi phòng EQ-01, chỉ mở lại P04, P05. Biên nhận giấy phép tách khỏi BIM và theo từng lần gửi. Tháng 7 giữ 9/11 dù chuyển thêm WO-12 từ tháng 6.

- **Tích hợp** · 36 vị trí, 95 skill và 122 đặc tả. 100 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 48 mẫu chính của 48 lệnh nghiệp vụ có 317 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Đã thử 143 bài tích hợp và kiểm hai tệp IFC mẫu, sáu CSV, JSON và sổ sáu trang. Trang thực hành qua 144 trạng thái, 183 lượt tải, hai ngôn ngữ và năm chiều rộng. Chưa giao nhận ở CDE, cơ quan cấp phép hoặc nơi vận hành. Sáu tuyến thay đổi cần nghiệm thu riêng cùng bộ ca cũ.
- **Gói máy cục bộ** · `dist/v0.34.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Chạy `python -B -m examples.workbench.delivery_chain`. Tiếp theo [0.35.0](docs/history/implementation-027-035.md#v0-35) xử lý các ca biên khi rà chéo, kiểm định tuyến, 360 ca theo nghề, 12 tuyến và điều kiện xác nhận tại đơn vị.
<!-- end-check -->

<a id="check-33"></a>
## 19/12/2026 · v0.33.0 · Hai đợt đo, thiết kế và phạm vi hoàn công

Đã nối [R21–R26 và tờ triển khai](docs/survey-chain.md). Tổng 340 ca theo nghề gồm 124 ca mới cho 31 vị trí. BM1 đổi 10 mm tại E2 làm L1 khép +2 → +12 mm, P7 đổi ΔZ +1 → +11 mm và ảnh hưởng hai bản tính móng. Rà lại A-01 với hai RFI và một đoạn lệch, giữ A-02.

- **Tích hợp** · 36 vị trí, 95 skill và 122 đặc tả. 100 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 48 mẫu chính của 48 lệnh nghiệp vụ có 317 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · ZIP 0.32 đạt 1.797 bài Python và hai phép thử .NET mô phỏng. Bản 0.33 đạt 74 bài tích hợp, 124 trạng thái và 158 lượt tải. Đã kiểm SVG, JSON, năm CSV và sổ mẫu năm trang. Rà chéo thêm phát hiện các ca cần siết về khóa công việc lặp, thời điểm xác nhận, quy đổi diện tích và số chi theo từng dòng. Giữ trong kiểm hồi quy 0.35 trước khi kết luận áp dụng.
- **Gói máy cục bộ** · `dist/v0.33.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Chạy `python -B -m examples.workbench.survey_chain`. Tiếp theo [0.34.0](docs/history/implementation-027-035.md#v0-34) nối danh mục tài sản, tệp IFC, biên nhận và ca trực.
<!-- end-check -->

<a id="check-32"></a>
## 19/12/2026 · v0.32.0 · Từ phụ lục mời thầu đến số đề nghị và chứng từ chi

Đã ghép [R11–R16 với hiện trường, tiến độ và PM](docs/supply-chain.md). 25 vị trí có thêm 100 ca, tổng 316 ca theo nghề. Phụ lục 240 → 265 → 270 m. Đợt giao dời 18 → 21/07, B5 thiếu 40 → 70 m. Sau khi trả hàng, số đã chi giữ 20 triệu đồng. Sửa BB-14 làm đề nghị giảm 415 → 413 triệu, số đã nhận giữ 200 triệu.

- **Tích hợp** · 36 vị trí, 93 skill và 120 đặc tả. 98 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 46 mẫu chính của 46 lệnh nghiệp vụ có 310 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Đã chạy sạch ZIP 0.30 sau sửa, đạt 1.723 bài Python. ZIP 0.31 đạt 1.761 bài. Mỗi gói qua hai phép thử .NET mô phỏng. Ở 0.32, 76 bài tích hợp chọn lọc đạt. Đã mở lại sáu bảng CSV, JSON và sổ Excel sáu trang. Trang thử 100 trạng thái và 128 lượt tải trên năm cỡ màn hình. Dữ liệu giả định, chưa đối chiếu sổ thực tế, chưa phát hành hoặc ghi sổ.
- **Gói máy cục bộ** · `dist/v0.32.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Chạy `python -B -m examples.workbench.supply_chain`. Tiếp theo [0.33.0](docs/history/implementation-027-035.md#v0-33) kiểm hai đợt đo, mốc, phòng, trích đo và phạm vi trả lại cho thiết kế.
<!-- end-check -->

<a id="check-31"></a>
## 19/12/2026 · v0.31.0 · Giao ban và đối chiếu chứng từ hiện trường

Đã ghép [R01–R10 với R17](docs/shift-chain.md). Có 19 vị trí được bổ sung 76 ca, tổng 292 ca theo nghề. Nhật ký 33 m² mới và 4 m² sửa lại. BB-12-B đưa số có biên bản lên 30 m², nghiệm thu lên 29 m². R17 giữ riêng 4 m² chờ nghiệm thu. Thử ca chồng giờ, ca qua đêm và phiếu đúng 04 giờ.

- **Tích hợp** · 36 vị trí, 91 skill và 118 đặc tả. 96 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 44 mẫu chính của 44 lệnh nghiệp vụ có 305 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Kiểm toàn bộ ZIP 0.30 phát hiện bước học thử để lộ lệnh BCF của hồ sơ công việc. Đã tách lại, thêm kiểm hồi quy theo nghề, dựng lại từ đúng gói gốc và giữ ứng viên chưa đạt ngoài dist. Gói sửa đạt 19 bài liên quan. Mốc 0.31 qua kiểm 76 trạng thái, 98 lượt tải và 313 lượt tải tại bàn lệnh. Đã mở lại JSON, bốn CSV và sổ mẫu bốn trang. Chưa xác minh chứng từ tại hiện trường.
- **Gói máy cục bộ** · `dist/v0.31.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Chạy `python -B -m examples.workbench.shift_chain`. Tiếp theo [0.32.0](docs/history/implementation-027-035.md#v0-32) nối phụ lục, ngày giao, nhập và trả hàng, đề nghị thanh toán cùng bằng chứng chi độc lập.
<!-- end-check -->

<a id="check-30"></a>
## 19/12/2026 · v0.30.0 · Từ thay đổi thiết bị đến bản in thử

Đã nối [R27–R30 và R36](docs/design-chain.md) qua bản trích, kết quả kiểm và PDF. Tải EQ-01 đổi 10 → 13,2 kN, hai cửa gió lệch −6 và +6 L/s. Tìm đúng hai tờ cần xem lại và tám tờ giữ nguyên. BCF-08 tách nhánh vẫn chờ. Chín vị trí đã thêm 36 ca, tổng 252 ca theo nghề.

- **Tích hợp** · 36 vị trí, 89 skill và 116 đặc tả. 94 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 42 mẫu chính của 42 lệnh nghiệp vụ có 301 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Bản giải nén 0.29 qua 1.690 bài Python và hai phép thử .NET mô phỏng. Ở 0.30, đã đối chiếu độc lập sáu tờ A3, S-01 đo 57 mm rồi 60 mm. Bản sai giữ S-02 phụ thuộc, S-03 giữ nguyên. Kiểm bốn cặp bản trích CSI qua 17 lượt gọi. Giao diện 9 vị trí qua 36 trạng thái, 48 lượt tải, hai ngôn ngữ và năm chiều rộng. Chưa gọi Autodesk, CSI, thiết bị đo hay máy in thật.
- **Gói máy cục bộ** · `dist/v0.30.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Chạy `python -B -m examples.workbench.design_chain`. Tiếp theo [0.31.0](docs/history/implementation-027-035.md#v0-31) sẽ ghép bảng công, nhật ký, bằng chứng QA/QC, HSE và chứng từ hai ca cho R17.
<!-- end-check -->

<a id="check-29"></a>
## 19/12/2026 · v0.29.0 · Điều hành dự án qua hai kỳ chốt

Đã ghép [R17–R20](docs/assignments.md). Bốn đầu việc có thêm 16 ca, tổng cộng 232 ca theo nghề. [Chuỗi tiến độ](docs/period-chain.md) chạy 16 lệnh cho mỗi bản. W30 làm 600, W31 thêm 100 m². Sửa T24 giảm 5 m² thì lũy kế còn 695, nghiệm thu 630, còn thi công 305 và cần 244 giờ công. Chi phí dự báo tách khỏi chuyển nhóm và chứng từ chi.

- **Tích hợp** · 36 vị trí, 87 skill và 114 đặc tả. 92 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 40 mẫu chính của 40 lệnh nghiệp vụ có 295 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Kiểm sạch gói 0.28 đạt 1.656 bài Python và hai phép thử .NET mô phỏng. Đã mở lại hai sổ báo cáo mẫu của 0.29, mỗi sổ 16 trang và 5 biểu đồ. Trong phương án ban đầu, giảm đỉnh từ 12 xuống 8 người làm mốc cuối lùi từ 31/07 sang 04/08 và giảm 0,8 triệu đồng theo chi phí mẫu. Trần 7 người không bố trí được. Chưa đọc MPP trực tiếp hoặc kiểm tại máy người lập.
- **Gói máy cục bộ** · `dist/v0.29.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Kiểm `python -B -m examples.workbench.assignments --verify`. Chuyển sang [0.30.0](docs/history/implementation-027-035.md#v0-30) với một thay đổi thiết bị từ bảng gán tải, lưu lượng tới khung nhìn, chủ đề phối hợp và bản in.
<!-- end-check -->

<a id="check-28"></a>
## 19/12/2026 · v0.28.0 · Nhận việc, nhập nhiều bảng và truy căn cứ

Ba bộ mẫu [CSV, JSON và Excel bốn trang](docs/workbench-manifest.md) cho cùng số khi nhập hai lần. Trong 16 dòng, T24 đổi từ 120 thành 145 m² gồm 5 m² sửa. Chỉ BB24 phải kiểm lại theo. Kết quả tuần là 620 m² mới và 540 m² nghiệm thu. [Ma trận ba yêu cầu](docs/standards-matrix.md) giữ cả hai căn cứ của Y03 cho đến khi người kiểm xác nhận lựa chọn và ngoại lệ.

- **Tích hợp** · 36 vị trí, 86 skill và 113 đặc tả. 91 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 39 mẫu chính của 39 lệnh nghiệp vụ có 287 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Bản giải nén v0.27.0 đạt đủ 1.613 bài Python và hai phép thử .NET mô phỏng. Ở v0.28.0 đã kiểm [định tuyến](docs/assignment-routing.md) cho 36 câu gốc và 36 cách nói lại, thêm 36 đề nghị. Ba đề nghị dùng được phần giới hạn đã kiểm trong 0.27, 33 đề nghị chờ đúng bộ xử lý. CLI và MCP đã đọc lại mẫu tải về, kiểm sai quyền, sai nguồn và mở lại theo vai trò. Chỉ lưu ghi chú có chủ ý trong kho thử riêng.
- **Gói máy cục bộ** · `dist/v0.28.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Mốc [0.29.0](docs/history/implementation-027-035.md#v0-29) ghép hai kỳ MS Project và Excel, phân bổ biên bản theo mũi, việc sau họp và biến động chi phí. Kiểm lại bộ nhập mẫu bằng `python -B -m examples.workbench.inbox` khi có thư viện Excel.
<!-- end-check -->

<a id="check-27"></a>
## 19/12/2026 · v0.27.0 · Kiểm đến dòng chứng từ và việc chuyển kỳ

Đã tái hiện [8 tình huống](docs/evidence.md) từ gói v0.26.0 rồi kiểm lại qua Hub. WK-B4 giữ 8 giờ công và chờ xác minh sản lượng. BO-11 còn thấy chênh −1 thanh. P7 giữ +3/−2/+1 mm, chưa đủ sổ đo. P01 trùng tên nhưng khác nội dung bị giữ riêng. W31 báo 100 m² trong kỳ, chưa tính lũy kế. WO-11 và WO-12 cùng chuyển ca, tỷ lệ tháng vẫn là 9/11.

- **Tích hợp** · 36 vị trí, 86 skill và 113 đặc tả. 91 lệnh chỉ đọc ngoại tuyến, 11 lệnh bổ sung khi bật chế độ lập và duyệt, 11 lệnh phụ thuộc kết nối và 0 đặc tả chưa đăng ký. Không tính tám lệnh tương thích tác vụ nền. 39 mẫu chính của 39 lệnh nghiệp vụ có 287 dòng, trong đó 71 dòng cần xử lý theo hồ sơ giả định. Có thêm 8 mẫu dùng hợp đồng gốc và 8 mẫu riêng theo vị trí.
- **Kiểm của Coordinator** · Đối chiếu lại 216 ca và 6 tuyến cũ, chỉ thay dấu kết quả của 19/76 lượt gọi. Kiểm trang Việt và Anh ở 5 độ rộng, 278 lượt tải trong mục Theo nghề. Kiểm 8 ca mới bằng MCP qua đầu vào, đầu ra chuẩn và đọc lại báo cáo. Mức kiểm tệp, siêu dữ liệu và kiểm trực tiếp dòng có ý nghĩa khác nhau. Xem [giới hạn theo nguồn](docs/evidence-field.md).
- **Gói máy cục bộ** · `dist/v0.27.0/` gồm mã nguồn, sáu bộ thực hành và trang ngoại tuyến. Kiểm tám mục bằng `SHA256SUMS.txt`, tái dựng trang từ bản giải nén và chạy lại ca mẫu.
- **Giới hạn** · Dùng dữ liệu tổng hợp hoặc phát lại bản trích được đóng kèm. Không mở phần mềm chuyên ngành, không sửa mô hình, ghi CDE, ký duyệt hay công bố. Chưa xác nhận với người làm nghề và hồ sơ tại đơn vị.

Mốc [0.28.0](docs/history/implementation-027-035.md#v0-28) xử lý giao việc, nhập nhóm bảng, đọc lại thay đổi và đối chiếu nhiều căn cứ. Dùng `python -B -m examples.workbench.evidence` để kiểm lại tám tình huống trước khi chuyển bước.
<!-- end-check -->

[Nhật ký đến v0.26.0](docs/history/coordination-through-026.md)
