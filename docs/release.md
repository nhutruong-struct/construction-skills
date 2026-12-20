# Tạo và xác minh gói phát hành ngoại tuyến

<a id="migrate-036"></a>
## Chuyển từ 0.35.0 sang 0.36.0

Giữ riêng bộ nguồn, kho và kết quả 0.35.0 để đối chiếu. Thử trên bản sao và lưu lại các biên nhận trước khi đổi phiên bản. Nếu phải quay lại, mở bản sao cũ với đúng phiên bản tương ứng.

1. **Bảng khối lượng và đơn giá.** Kiểm lại các bảng đã tính từ văn bản có dấu phân cách. Dòng có `300.000` hoặc `1.250` cần xác định cách ghi trước khi tính lại từ nguồn. Số trong ô Excel kiểu số và số JSON đã có giá trị xác định. Với văn bản, khai `number_format` gồm `decimal` và `thousands`. Ví dụ `{"decimal":",","thousands":"."}` cho `1.500` bằng 1500. Dùng `{"decimal":".","thousands":null}` cho 1,5. Nếu chưa khai, nhập tiền VND bằng số nguyên liền. Xem [cách nhập](workbench-input.md), [cách khai riêng cho BOQ, đơn giá và hệ số](tables.md) và [cách trả lại suất bản dán](workbench-input.md#release-draft). Với `takeoff-v1` và `boq-v1` đã có sẵn trong kho cũ, kể cả chuỗi `"12.375"` cũng có thể bị chặn nếu thiếu dấu chuẩn hóa. [Chạy lại từ nguồn hoặc nhập bản sao đã xác minh bằng mã mới](tables.md#migrate-quantity). Không sửa bản gốc.
2. **Thống kê cốt thép.** Bổ sung `max_center_distance_mm` cho mỗi cặp nối chồng của `revit_bbs_review` theo chỉ dẫn thiết kế đã xác minh. Đọc `measured_center_distance_mm` cạnh giới hạn đã khai. Không lấy số trong [mẫu BBS](revit-bbs.md) làm giới hạn thiết kế.
3. **Add-in của Hub.** Chủ repo cần tự dựng và cài lại [add-in 0.4.0](native-bridges.md) dùng giao thức 2 trước khi thử. Xác minh lại tiến trình, tài liệu và phiên mới qua `native_status`. Bỏ mã tài liệu, kế hoạch và quyền của phiên cũ. Đợt này chỉ thử bằng tiến trình giả lập độc lập.
4. **Nhận việc.** Cập nhật danh mục thành [38 vị trí và 11 tổ](vi-roles.md). Sáu skill thợ cũ chuyển sang đội trưởng và phụ lục tương ứng. Giữ mã tổ trong sổ cũ. Tám vị trí bổ sung gồm tư vấn giám sát, Ban quản lý dự án, cơ điện hiện trường, phòng cháy chữa cháy, chạy thử, thí nghiệm vật liệu, dự toán và hồ sơ hoàn công. Nêu rõ bên tham gia khi giới thiệu để chọn đúng hồ sơ.
5. **Máy khách.** Nạp lại đặc tả lệnh. Đọc `truncated`, `report_count` và `stored_count` ở từng trang `read_report` và trong `job_status`. Hết trang chỉ có nghĩa đã đọc hết phần lưu. Với báo cáo cũ thiếu dấu xác nhận, tác vụ cùng chế độ còn hạn chỉ có thể cho biết dữ liệu bị cắt hoặc thiếu tệp. Nếu không đủ căn cứ, cả hai lệnh trả `truncated=null` và `report_count=null`, kể cả với báo cáo ngắn. Vẫn tra được từng trang đã lưu. [Chạy lại trên bản sao](openbim.md) để lập BCF từ báo cáo mới. [Bản trích Navisworks](verify-navis.md) cũ vẫn đọc được, giữ các trang cùng định dạng trong từng báo cáo.

## Đóng gói để kiểm tại máy

Chạy [bộ đối chứng](acceptance-35.md) trước khi đóng gói và trong thư mục giải nén mới. Đối chiếu `assurance-results.json`, sổ Excel, bảng nhãn song ngữ và các mẫu của [36 đầu việc](assignments.md). Sổ thử tại đơn vị đã điền chỉ được lưu riêng. Không thêm đầu ra trong `.qa/` vào danh sách phát hành.

Lệnh đóng gói lấy số phiên bản từ `INFO["version"]` trong [Hub](../servers/hub.py). Chạy từ thư mục gốc bằng Python 3.13 của repo. Kiểm trang ngoại tuyến, các bảng tính BBS và mẫu Navisworks trước khi đóng gói. [Xem các lệnh kiểm tích hợp](../HANDOFF.md).

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -B -m examples.workbench.assurance --verify
& $py -B -m servers.release build
& $py -B -m servers.release verify
```

Ví dụ ở 0.36.0, thư mục đích mặc định là `dist/v0.36.0/`. Thư mục chứa ZIP mã nguồn, ZIP BBS, `construction-navis-v0.36.0.zip`, `construction-link-v0.36.0.zip`, `construction-cde-v0.36.0.zip`, `construction-handover-v0.36.0.zip`, `construction-acceptance-v0.36.0.zip`, `index.html` và `SHA256SUMS.txt`. Tám dòng trong SHA-256 đối chiếu bảy ZIP và trang. Có thể thử đóng gói ở một thư mục mới.

```powershell
& $py -B -m servers.release build --output .test-release-036
& $py -B -m servers.release verify .test-release-036
```

[Các bài nghiệp vụ](professional-acceptance.md) nằm trong ZIP mã nguồn. Tệp `professional-results.json` chỉ gồm dữ liệu mẫu được kiểm. Sau khi giải nén, chạy `python -B -m examples.workbench.proof --verify` tại thư mục `construction-skills` để dựng lại toàn bộ kết quả từ đầu vào. Bộ nhận việc còn có thể dùng độc lập từ `index.html`.

Khi cần thêm tệp, rà nội dung rồi liệt kê chính xác từng đường dẫn trong [danh sách cho phép](../servers/release-files.txt). Gói BBS kèm hai bộ JSON, CSV và Excel từ lượt phát lại, hướng dẫn, sổ theo dõi và [dòng sai lệch mẫu](../examples/lots/samples/bbs-review.csv). Gói BBS có thêm hai bảng tính kho, sáu bộ đầu vào, kết quả, CSV và hướng dẫn kiểm kho. Khi cập nhật mẫu kho, chạy `python -m examples.lots.bbs_stock --build` trước khi dựng lại trang. Giữ dữ liệu dự án, tệp Autodesk của máy thử, thông tin truy cập và biên nhận gốc ngoài danh sách. Giữ cùng nội dung và kiểu xuống dòng để tái lập mã băm. Gói ZIP dùng thứ tự, thời điểm và quyền tệp cố định, với chế độ lưu trực tiếp để kết quả độc lập phiên bản thư viện nén.

Gói Navisworks có 10 tệp gồm hướng dẫn, giấy phép, ba cặp JSON đầu vào và kết quả (`match`, `drift`, `held`), `navis-match.bcfzip` và `navis-receipt.json`. Kết quả dùng dữ liệu mô phỏng để kiểm ngoại tuyến. [Xem cách đối chiếu ba tình huống](navis-trial.md).

Gói 4D/5D có 18 tệp gồm hướng dẫn, giấy phép, bốn nguồn JSON, lịch CSV, BOQ Excel, phiếu kiểm Excel, JSON đối chứng và bốn cặp đầu vào và kết quả. Dùng `python -m examples.link.trial --input ../link --tables` sau khi giải nén cạnh mã nguồn vào thư mục `link`. Xem [cách kiểm theo ngày chốt](link-4d5d.md).

Gói CDE có 18 tệp gồm hướng dẫn, giấy phép và tám cặp JSON đầu vào và kết quả. [Kiểm bản chụp và biên nhận](cde-snapshot.md) sau khi giải nén cạnh mã nguồn vào thư mục `cde`.

Gói bàn giao có 18 tệp gồm IFC thiết bị, hai nguồn, yêu cầu gọi Hub, phiếu Excel, CSV tài sản, năm cặp JSON, hướng dẫn và giấy phép. Giải nén vào thư mục `handover` cạnh mã nguồn để [kiểm ba thiết bị](handover.md).

Gói kiểm trước 1.0 có 129 tệp. Mỗi nghề có hai CSV và một biên bản JSON. Có thêm biên bản giao ca, bốn mẫu IFC, một IDS, kết quả IFC/IDS, một BCF 3.0 và biên bản, kiểm kê thư viện, danh sách wheel, ba hướng dẫn và giấy phép. Giải nén cạnh mã nguồn vào thư mục `acceptance` để [chạy lại các ca](acceptance.md). Tài liệu trong từng ZIP trỏ vào tệp có sẵn trong gói hoặc ghi đường dẫn tương ứng trong ZIP nguồn.

Lệnh `verify` dùng checkout cùng phiên bản và nội dung. Nó đối chiếu SHA-256, so từng tệp với nguồn đã duyệt, giải nén tất cả ZIP vào thư mục tạm, rồi dùng mã đã giải nén để phát lại BBS, phát lại Navisworks, so hai bản 4D/5D, đối soát bản chụp CDE, tính lại nháp bàn giao, so sổ của 38 nghề, kiểm dấu băm đầu vào và dựng trang trong bộ nhớ. Phép này không chạy lại thư viện hình học, trình duyệt hay chương trình desktop. Sau khi kiểm đạt, `build` chuyển gói đã kiểm vào thư mục đích mới.

Có thể tự phát lại từ ZIP nguồn sau khi đối chiếu SHA-256 từ nơi nhận tin cậy. Giải nén vào thư mục riêng, vào thư mục `construction-skills` bên trong và dùng đường dẫn tuyệt đối tới Python của repo.

```powershell
& $py -B -m examples.lots.bbs_trial
& $py -B -m unittest discover -s tests -p "test*bbs*.py"
& $py -B -m unittest tests.test_roles tests.test_page
& $py -B -m examples.acceptance.shifts
& $py -B -m examples.acceptance.ifc
& $py -B -m examples.handover.source
& $py -B -m examples.handover.trial --roundtrip
& $py -B -c "from pathlib import Path; from servers.guide import render; assert Path('index.html').read_bytes() == render().encode('utf-8')"
```

Để kiểm hai bộ mẫu BCF, giải nén gói Navisworks vào `navis` và gói kiểm trước 1.0 vào `acceptance` ngang cấp với thư mục `construction-skills` đã giải nén. Từ `construction-skills`, chạy lệnh sau để đối chiếu gói BCF với kết quả mô phỏng.

```powershell
& $py -B -m examples.field.navis_trial --check-client --receive ../navis/navis-match.bcfzip
& $py -B -m examples.acceptance.bcf_trial --check-client --receive ../acceptance/viewpoints.bcf
```
