# Đối chiếu tiến độ và chi phí 4D/5D tại hai ngày chốt số liệu

**Bộ thử v0.15.0 · DEMO-VN, sàn T02.** Dữ liệu giả định cho kỹ sư tiến độ (Planning), kỹ sư khối lượng (QS) và điều phối BIM. Công việc 4D gắn đối tượng với thời gian thực hiện. Phần 5D gắn từng phép đo với dòng dự toán, trọng số và đơn giá. Mục tiêu là truy được ngày, lượng và tiền về đúng nguồn. Số tiền dự tính cho cả phạm vi, chưa có xác nhận khối lượng hoàn thành, thuế hay quyền thanh toán.

## Bắt đầu bằng một phép tính tay

Bản A có 12 m³ bê tông sàn và 60 m² ván khuôn. Bê tông đổ hai đợt. Tính lượng của mỗi đợt với trọng số 25% và 75%, nhân đơn giá 1.250.000 đồng/m³ rồi so tổng với dòng BOQ 001. Ván khuôn dùng một cơ sở đo khác. Tránh ghép trực tiếp mọi dòng công việc với mọi dòng chi phí theo mã sàn.

| Kiểm | A · 24/04/2026 | B · 28/04/2026 |
|---|---|---|
| Bê tông phân bổ | 3 + 9 = 12 m³ | 5,76 + 8,64 = 14,4 m³ |
| Kết thúc dự báo | 05/05 | 07/05 |
| Bê tông · 001 | 15.000.000 đ | 18.720.000 đ |
| Ván khuôn · 002 | 10.800.000 đ | 11.880.000 đ |
| Phạm vi thay đổi | 2 cái theo 003, 60.000 đ | 8,5 m theo 004, 425.000 đ |
| Tổng | 25.860.000 đ | 31.025.000 đ |

Bản B tăng **5.165.000 đồng**. Giữ đơn giá A cho lượng B trên các mã chung để tách 4.080.000 đồng do lượng và quy tắc đo. Phần thay đơn giá là 720.000 đồng. Hai mã thêm và bớt làm tăng ròng 365.000 đồng. Chênh ngày giữa hai lần dự báo là ngày lịch. Độ trễ so với kế hoạch gốc tính theo ngày làm việc. Trong ca này cả hai đều là hai ngày.

## Tệp và lệnh kiểm

Giải nén gói liên kết vào thư mục riêng. Mở `review.xlsx` để xem bản tổng hợp, lịch, BOQ và các dòng nối. Đọc mã như 001 dưới dạng văn bản. Tệp `link-control.json` là kết quả kiểm độc lập bằng lịch duyệt từng ngày và phân số trên mẫu cố định. Hai báo cáo đối chứng được ghi sẵn trong dữ liệu mẫu. Chưa có báo cáo từ kỹ sư thực địa hay xác minh giá thị trường.

Từ thư mục mã nguồn, chạy Python của repo. Không cần mở ứng dụng BIM.

```powershell
python -m examples.link.trial
python -m examples.link.trial --tables
python -m examples.link.trial --case codes
python -m examples.link.trial --input examples/link --tables --full
python -m unittest discover -s tests -p "test_link*.py"
```

Thay `examples/link` bằng thư mục riêng chứa đúng bốn JSON. Với `--tables`, đặt thêm `wbs.csv` và `boq.xlsx` bên cạnh. Hai bảng thay toàn bộ danh sách công việc và đơn giá tương ứng, giữ nguyên metadata, lịch và báo cáo đối chứng. Đọc Excel cần openpyxl và defusedxml. Dùng `--input link-reports-input.json --full` để kiểm một tệp đầu vào gộp đã tải từ trang. So JSON theo nội dung với tệp kết quả cùng tên ca.

| Tình huống | Kết quả mong đợi |
|---|---|
| base | Khớp hai báo cáo của từng bản, đủ tổng và phần thay đổi |
| codes | Tổng trọng số 110%, một liên kết sai WBS, một mã BOQ 404 chưa có. Giữ riêng nhóm thiếu và nhóm mơ hồ |
| price | Thiếu giá 001, chỉ tạm tính 12.305.000 đồng ở B |
| reports | Kết quả dự báo và tiền tính được lệch báo cáo Planning, QS. Chuyển đúng mã cho người kiểm |

## Yêu cầu dữ liệu cho bốn nguồn

Mỗi JSON dùng cùng mã `project`, `scope`, có hai đối tượng `before` và `after`. Mỗi bản ghi `source`, `revision`, `data_date` theo YYYY-MM-DD. Giữ ổn định mã nguồn qua hai kỳ, dùng hai lần sửa khác nhau, ngày chốt sau không lùi. Bốn ngày chốt của một kỳ phải giống nhau. Tách lần sửa hồ sơ khỏi phiên bản lịch gốc và đơn giá. Mã phân biệt chữ hoa thường, dài tối đa 48 ký tự ASCII, bắt đầu bằng chữ hoặc số và dùng dấu gạch ngang, gạch dưới, dấu chấm giữa các đoạn. Dùng mã ổn định đã kiểm tra, giữ bảng quy đổi về ID gốc bên phía người cung cấp.

- `model.json` gồm tối đa 256 phép đo. Giữ `measure_id`, `element_id`, `basis` (cơ sở đo), `rule` (quy tắc đo), `unit`, `quantity`. Khối lượng đo, lượng phân bổ và khối lượng trong `qs_report` dùng chuỗi có dấu chấm thập phân, không phân nhóm hàng nghìn. Phần nguyên chỉ được bắt đầu bằng 0 khi chính nó là `0`. Chuỗi như `"0300.000"` sẽ dừng lệnh với `LEADING_ZERO_QUANTITY`. Kiểm lại số gốc và dấu phân cách trước khi nhập lại. Lệnh dừng để kiểm lại cách ghi số cả bảng khi phần nguyên từ 1 đến 999 và phần lẻ có đúng ba chữ số, tận cùng bằng 0. `"0.250"` và `"1234.560"` hợp lệ. `"1.234"` và `"300.125"` được đọc là số thập phân mà không cảnh báo về dấu phân cách. Kiểm lại nguồn để viết `"1250"` hoặc `"1.25"` khi gặp `"1.250"`. Duy nhất một phép đo cho mỗi cặp đối tượng và cơ sở đo. Không ghi cả gross và net hoặc đồng thời cha và con cho cùng công tác. Nguồn phải được QS kiểm trước, bộ này không đọc hình học để phát hiện mọi phép đo chồng lấn.
- `schedule.json` giữ kế hoạch gốc, mã lịch, tuần làm việc, ngày nghỉ, múi giờ Asia/Ho_Chi_Minh, các nút WBS và tối đa 64 công việc. WBS là cấu trúc phân chia công việc. Chỉ gắn vào mã work. Ghi rõ actual_start, actual_finish hoặc null và số ngày còn lại. Quan hệ FS yêu cầu kết thúc việc trước rồi mới bắt đầu việc sau, lag tính theo ngày làm việc nguyên không âm. Chốt cuối ngày. Lịch mẫu nghỉ cuối tuần, 30/04 và 01/05. So mã, ngày bắt đầu và kết thúc dự báo, độ trễ với `planning_report`.
- `boq.json` giữ bảng khối lượng BOQ, tối đa 256 mã, vùng, tiền tệ VND, nguồn giá, lần sửa, ngày báo giá và hạn dùng. Đơn giá là chuỗi số nguyên dương, thiếu dùng null. Đối chiếu từng đơn vị, lượng, tiền, tổng và thông tin nguồn với `qs_report`. Các trường source và revision trong hai báo cáo nhận diện hồ sơ đang được kiểm.
- `mapping.json` ràng buộc đúng mã nguồn và lần sửa ba bảng kia. Tối đa 1.024 liên kết. Mỗi dòng xác định mã đo, hoạt động, WBS, BOQ và trọng số dương. Tổng trên một phép đo phải bằng 1 chính xác. Lượng và trọng số đầu vào là chuỗi thập phân tối đa sáu số lẻ. Đơn vị hỗ trợ m, m2, m3, kg, t, ea. Không tự đổi đơn vị. Số lượng ea sau phân bổ phải nguyên.

Trong CSV, dùng thêm một dòng cho mỗi công việc tiền nhiệm, giữ các cột khác giống nhau. Với công việc đầu, để trống ba cột quan hệ. Trong Excel giữ mã ở dạng văn bản, không dùng công thức, hàng ẩn hay liên kết ngoài. Khi thêm ngày nghỉ hoặc thay kế hoạch gốc, đổi mã lịch hoặc baseline tương ứng. Mỗi lần sửa dùng cùng phạm vi công tác có đo lường. Tách mốc quản trị ngoài phạm vi khỏi tập này.

## Gọi qua Hub

Đăng ký riêng bốn JSON bằng `servers.local add` trên kho thử được phép. Lệnh `bim_link_4d5d` chỉ nhận bốn mã nội bộ. Ví dụ dưới đây dùng thư mục dữ liệu thử mới bên ngoài hồ sơ công trình.

```powershell
foreach ($key in 'model','schedule','boq','mapping') {
  python -m servers.local --project link-demo add $key "examples/link/$key.json"
}
python -m servers.local --project link-demo call bim_link_4d5d '{"model_id":"model","schedule_id":"schedule","boq_id":"boq","mapping_id":"mapping"}'
```

Dùng `read_report` với `report_id` và lấy đủ trang. Xuất riêng `links_id` qua `servers.local --project link-demo export` tới tệp JSON mới. Bản JSON chi tiết giữ dấu băm nội dung theo cách chuẩn hóa cục bộ. Dấu băm không chứng thực người lập. Giá trị `unmatched` và `ambiguous` đếm mã đo theo từng lần sửa, ưu tiên nhóm thiếu khi cùng mắc cả hai. Mọi nguyên nhân còn trong `issues`.

Mỗi dòng BOQ được làm tròn nửa lên một lần đến đồng. Phần nguyên đã phân bổ được bù theo số dư lớn nhất, khi bằng nhau dùng thứ tự mã đo, việc và BOQ. Lô lỗi chỉ hiển thị số tạm tính của phần hợp lệ. Khi `complete=false`, chênh lệch tiền để null. Mã bị dùng lại sai nghĩa, thực tế đã ghi bị sửa hoặc thiếu đối chứng phải được người phụ trách xử lý. Không phê duyệt, sửa lịch, mô hình, dự toán hay gửi dữ liệu ra ngoài.
