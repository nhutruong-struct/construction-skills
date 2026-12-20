# Kiểm ngoại tuyến v0.36.0 và chuẩn bị thử tại đơn vị

[Trang thực hành](../index.html#reviews) · [Sổ Excel sáu trang](../examples/workbench/assurance-results.xlsx) · [Báo cáo JSON](../examples/workbench/assurance-results.json) · [Mã kiểm](../examples/workbench/assurance.py)

**36 hồ sơ đã qua bộ kiểm trên dữ liệu giả định. Cả 38 vị trí còn chờ đối chứng tại đơn vị.** R01–R36 gồm 30 hồ sơ của vị trí và sáu sổ tổ do đội trưởng nhập thay. Tám vị trí mới có [bài nhận việc và kiểm giao ca](acceptance.md), dùng chung lệnh kiểm chuyên môn theo nguồn. Mở **Theo nghề → Kiểm tra bàn giao giữa các vị trí** để xem từng thay đổi, dò số cần giữ nguyên, xem dấu SHA-256 hoặc tải sổ. Các nút trên trang chỉ đọc dữ liệu đóng kèm.

## Đếm theo từng việc

| Phạm vi | Kết quả ngoại tuyến | Cách kiểm độc lập |
|---|---|---|
| [Bộ gốc](professional-acceptance.md) | 36 × 6 = 216 ca | Đủ, thiếu, sai, sửa hoặc lặp, từ chối quyền và trả lại đúng hồ sơ. |
| [Đầu việc bổ sung](assignments.md) | 36 × 4 = 144 ca | Đối chứng, sai một phần, thay thế hoặc nhập lặp và mở lại đúng dòng bị trả. So lần lưu ở vai trò nhận và kho khác. |
| [Định tuyến](assignment-routing.md) | 108 câu chọn đúng lệnh | Mỗi vị trí dùng một câu gốc, một cách nói khác và một việc mới. Đối chiếu tên lệnh, vai trò, skill và mã hồ sơ bổ sung. |
| Giới hạn truy cập | 108 × 3 = 324 tình huống dừng | Thử từng câu khi thiếu nguồn, chưa xác nhận quyền đọc hoặc chưa chọn đích. Cả danh sách lệnh Hub và lệnh ứng dụng đều phải trống. |
| Bàn giao | 6 tuyến gốc, 6 tuyến bổ sung | Kiểm 76 lượt gọi trong sáu tuyến gốc. Sáu tuyến bổ sung có 23 chỉ tiêu thay đổi và 30 chỉ tiêu giữ nguyên. |

Tổng **360 ca theo nghề** chỉ gồm hai hàng đầu. Một ca đạt khi xử lý đúng tình huống, kể cả phải trả lại hồ sơ. Các dòng cần xử lý vẫn giữ trạng thái chờ. Số ca không đo khả năng thao tác trực tiếp trên phần mềm hoặc mức độ sẵn sàng phát hành 1.0.

## Chạy lại toàn bộ

Tại thư mục gốc, dùng Python của dự án. Đổi đường dẫn đầu ra cho mỗi lần chạy. Chương trình không ghi đè thư mục đã có.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -X utf8 -m examples.workbench.assurance --verify --output .qa/acceptance-35
& $py -B -m unittest tests.test_assurance tests.test_role_assignments tests.test_handoff_periods tests.test_handoff_scope tests.test_handoff_delivery
```

Lệnh thứ nhất chạy lại [216 ca và sáu tuyến gốc](../examples/workbench/proof.py) và [144 ca bổ sung](../examples/workbench/assignments.py) trong kho thử riêng. Đối chiếu từng bộ với JSON đã lưu, đọc câu giao việc từ bốn phụ lục nghề, gọi `work_route`, chạy các tuyến bổ sung rồi so báo cáo tổng. Lệnh thứ hai kiểm thêm sai vai trò, phủ định, từ chối chạy, đổi nguồn và dữ liệu tổng hợp bị sửa. Câu nhắc đến ứng dụng đang mở chỉ là văn bản thử.

Trong thư mục mới có `report.json`, sáu CSV UTF-8 và `review.xlsx` khi có `openpyxl`. Bộ kiểm mở lại từng tệp và đối chiếu giá trị. Sáu trang theo thứ tự sau.

1. **Vị trí** ghép mã R01–R36 với tên nghề, lệnh, hồ sơ, dòng bị trả, cách sửa, người nhận và dấu từng kết quả. Hai dấu trên mỗi hàng tính từ JSON đã chuẩn hóa của riêng vị trí trong hai bộ ca.
2. **Định tuyến** liệt kê câu nguyên văn và lệnh đã chọn. `needs_input` cần bổ sung dữ liệu hoặc đích. `unavailable` dừng vì quyền đọc chưa được xác nhận.
3. **Bàn giao** tóm tắt các tuyến B01–B06 và L01–L06.
4. **Chỉ tiêu** có đơn vị, giá trị trước và sau, cùng khóa để tra trong JSON.
5. **Nguồn** liệt kê mã và SHA-256 cho từng tuyến bổ sung. Đọc hướng dẫn của tuyến để phân biệt tệp gốc, bảng JSON và kết quả bên nhận.
6. **Thử tại đơn vị** có điều kiện riêng cho từng nghề. Các cột bằng chứng để trống. Mở `field.csv` trong thư mục đầu ra nếu chỉ cần danh sách này.

Muốn truy về bộ đầu vào, chạy riêng một vị trí. Ví dụ với kỹ sư kế hoạch, kiểm mã công việc qua hai kỳ và đối chiếu giờ công trước khi xem năng suất.

```powershell
& $py -B -m examples.workbench.proof --role vn-planning-engineer --output .qa/plan-original
& $py -B -m examples.workbench.assignments --role R18 --output .qa/plan-revised
```

## Số nào phải thay đổi khi người nhận mở lại

| Tuyến | Dữ liệu được sửa | Bên nhận phải tính lại | Phần độc lập |
|---|---|---|---|
| [L01 · R17 → R18](handoff-periods.md) | Phân bổ BB-50 | M01 từ 32 lên 33 m², M02 từ 26 còn 25 m² | Tổng 72 m² đã nghiệm thu, M03 vẫn 14 m² |
| [L02 · R13 → R11](handoff-scope.md) | Lùi D2 qua ngày cần | B5 thiếu theo phiếu từ 43 lên 70 m, thiếu theo kế hoạch từ 40 lên 70 m | Đến 24/07 vẫn có thể cấp 27 m của D2 |
| [L03 · R21 → R23](handoff-scope.md) | Nâng BM1 đợt 2 thêm 10 mm | Sai số khép L1 từ 2 lên 12 mm. Hai mực nước BH01 tăng 0,010 m | BH02 giữ 99 m, số đo đợt 1 giữ nguyên |
| [L04 · R01 → R18](handoff-periods.md) | Sửa công sau chốt | B5 từ 4 còn 3 giờ công, năng suất từ 3 lên 4 m²/giờ công, cần 12 thay vì 16 giờ | 12 m² thi công mới và 2 giờ công ca sau tại B6 |
| [L05 · R31 → R33](handoff-delivery.md) | Thay nội dung P01.ifc cùng tên | Một thiết bị đổi phòng, mở lại P04 và P05, giữ một phiếu chờ xác minh | Tháng 7 đúng hạn 9/11, hai phiếu tồn chuyển ca |
| [L06 · R32 → R31](handoff-delivery.md) | Nhận muộn phản hồi vòng một | Chỉ còn vòng hai chờ. Một liên kết tờ phải kiểm | Diện tích 4.820 m², hai gói BIM đủ hồ sơ |

## Ghi bằng chứng riêng tại đơn vị

Sao chép trang **Thử tại đơn vị** sang nơi lưu hồ sơ được phép, ngoài kho mã, gói phát hành và trang công khai. Mỗi lần thử có mã riêng. Dùng bản sao đã ẩn dữ liệu nhạy cảm và xác minh phạm vi được đọc. Ghi phần mềm, phiên bản, mã hai lần sửa, lỗi hoặc phần thiếu và giá trị bên nhận tính độc lập trước khi xem kết quả máy. Giữ đơn vị, mốc thời gian, mã chứng từ và sai khác. Người kiểm và bên nhận xác nhận trong quy trình của đơn vị. Nếu thiếu nguồn, thẩm quyền hoặc môi trường, giữ trạng thái chờ và ghi lý do.

Không đưa sổ đã điền vào lệnh dựng trang, không dùng `--refresh` cho hồ sơ thật. Các bài kiểm trên tệp trích CSI, MS Project, IFC, PDF, BCF hoặc bản mô phỏng không xác nhận ứng dụng gốc, bản in giấy, máy nhận, dịch vụ CDE hay cơ quan tiếp nhận. Xem thêm [điều kiện trước khi áp dụng](../ROADMAP.md#điều-kiện-còn-chờ-trước-khi-kết-luận-tại-đơn-vị).
