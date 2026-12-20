# Từ Revit đến bảng khối lượng kết cấu

[Mở mô hình minh họa và tải bảng tính](../index.html#concrete) · [Đọc skill](../skills/concrete-review/SKILL.md)

## 1. Nhận lô

Nói “Tôi là QS. Bóc bê tông và cốp pha cho móng, cột, dầm, sàn từ bản trích Revit B, đối chiếu với A”. Nếu cần đọc trực tiếp, thay “từ bản trích” bằng “trên Revit đang mở”. AI chọn quy trình, xin bản chốt và kiểm tra công cụ thực có. Việc chọn skill không cấp quyền chỉnh mô hình. Với mô hình mở, xác minh PID, tài liệu, lần sửa và phạm vi trước khi đọc bằng RevitBridge.

Chốt quy tắc đo theo hợp đồng, lấy đủ cấu kiện tiếp giáp, hồ sơ WBS, BOQ và nguồn đơn giá. Chuẩn bị mã Mark ổn định và duy nhất giữa hai bản. Với bản không có Mark, mã tái sử dụng hoặc đổi tên, yêu cầu bảng nối trước khi tính chênh. Tách các lô khác tài liệu. Rà phần tiếp xúc ngoài ranh lô trước khi chia tệp.

## 2. Đọc dữ liệu

Công cụ `revit_concrete_review` chỉ xử lý dữ liệu đã trích, tối đa 64 cấu kiện, 256 thanh đơn và 64 dòng bản chốt trước trong cùng hệ tọa độ. Khi làm từ xa, tải JSON đầu vào mẫu trên trang và đối chiếu tên trường.

- `document`, `revision`, `as_of` là mã tài liệu, lần sửa, ngày chốt ISO. Giữ tham chiếu hồ sơ gốc trong nội bộ dự án.
- Mỗi dòng `members` có `element_id`, `type_id`, `level` (ID tầng tham chiếu), `mark`, `category`, `kind`. ID ở dạng chuỗi. Dầm có thể cần đọc Reference Level. ID tầng không xác định tọa độ thực tế. Dầm thử tham chiếu tầng 2607 nhưng đỉnh ở Z = 3.000 mm. Tầng 355 là tầng tham chiếu của các cấu kiện còn lại.
- Đọc đúng một Solid có sáu mặt phẳng, mỗi mặt một vòng kín gồm bốn đoạn thẳng. Chuyển hình học về hệ chung trước khi lấy tọa độ. Trong `faces`, mỗi vòng ghi bốn đỉnh XYZ theo thứ tự, đơn vị mm nguyên, bỏ điểm đóng trùng. Chỉ chuẩn hóa số đo sát mm nguyên trong 0,001 mm. Dừng khi có lỗ, vát, nghiêng, trục xoay, tiết diện thay đổi hoặc chỉ có hộp bao.
- Lấy riêng `volume_m3` từ Volume, `solid_m3` từ thể tích khối và `concrete_m3` từ vật liệu bê tông duy nhất. Ba giá trị phải bằng nhau ở cùng độ chính xác. Ghi chuỗi số dùng dấu chấm, bỏ số 0 thừa sau phần lẻ. So với kích thước hình học ở dung sai 0,000001 m³. Dừng khi có phần giao thể tích dương, xử lý cách phân chia phần giao rồi mới đo lại.
- Trong `bars`, mỗi thanh có ID riêng, ID chủ, đường kính danh nghĩa, chiều dài đo và hai đầu đường tim theo mm. Chỉ nhận thanh đơn thẳng song song trục. Nếu không có bản trích thép, để danh sách rỗng và ghi rõ phần thiếu. Không kiểm thiết kế, lớp bảo vệ hay va chạm tổng quát.
- `plan` có một dòng cho mỗi Mark gồm mã WBS, BOQ, ngày kết thúc, giá nguyên dương đồng/m³ và đồng/m². Trễ là số ngày lịch quá hạn nếu công việc còn mở. Xác minh trạng thái thực trước khi sử dụng. Quy đổi theo lịch làm việc và phân tích đường găng nằm ngoài công cụ này.
- `baseline_revision` là lần sửa cũ. `baseline` lấy Mark và hai khối lượng thuần đã kiểm từ bản cũ cùng tài liệu, cùng nguyên tắc đo. Khi chưa có bản cũ, dùng null và danh sách rỗng tương ứng.

## 3. Đối chiếu thử nghiệm ngày 18/12/2026

Revit 2024.3, RevitBridge 2.5.2. Số đo lấy trực tiếp từ hai phương án tạm trong một tài liệu thử. Đây là hai trạng thái mô hình trong cùng lượt thử, chưa thử hai tệp RVT độc lập. Phương án đầu dùng sàn nhiều lớp đã bị loại. Lần cấu hình tiếp theo bị Revit từ chối do thuộc tính mép sàn. Cả hai đều hoàn tác. Lần đo cuối dùng sàn bê tông đơn lớp dày 200 mm, điều chỉnh bề rộng từ 3.000 lên 3.600 mm, giữ chiều dài 6.000 mm.

| Mark | ID thử | Bê tông (m³) | Cốp pha sau trừ (m²) |
|---|---|---:|---:|
| M01, M02 | 306504, 306506 | 0,972 mỗi móng | 2,7 mỗi móng |
| C01, C02 | 306505, 306507 | 0,405 mỗi cột | 4,32 mỗi cột |
| D01 | 306509 | 0,864 | 7,2 |
| S01 bản A | 306539 | 3,6 | 19,89 |
| S01 bản B | 306548 | 4,32 | 23,73 |

Tính bốn mặt bên móng và cột, hai bên dài và đáy dầm, đáy và bốn cạnh sàn. Trong bảy cặp tiếp xúc, chỉ trừ trên các mặt thuộc phạm vi tính. Trừ 0,18 m² mỗi cột và 1,71 m² đáy sàn. Không lấy tổng diện tích tiếp xúc nhân hai. Điều kiện mẫu giả định không đặt cốp pha ở mặt áp sát. Với đợt đổ riêng, móng đổ sát đất hay biện pháp khác, cần đối chiếu lại với QS.

Bốn thanh ở C01 có ID 306516 đến 306519. Type 16M trả đường kính danh nghĩa 15,9 mm, mỗi thanh dài 2.800 mm. Tính khối lượng lý thuyết theo tiết diện tròn và mật độ minh họa 7.850 kg/m³, làm tròn từng thanh 0,001 kg rồi cộng được 17,456 kg. Chỉ thống kê phần thép đã dựng thử, không ngoại suy sang cấu kiện khác.

| Phương án | Bê tông | Cốp pha | Tạm tính chưa gồm thép |
|---|---:|---:|---:|
| A | 7,218 m³ | 41,13 m² | 21.109.500 đ |
| B | 7,938 m³ | 44,97 m² | 23.149.500 đ |
| B trừ A | +0,72 m³ | +3,84 m² | +2.040.000 đ |

WBS, BOQ, ngày hoàn thành và giá 1.500.000 đ/m³, 250.000 đ/m² là giả định. Ngày chốt 18/12/2026, hai móng cùng WBS 01.01 trễ hai ngày lịch nếu còn mở. Không cộng thành bốn ngày. Hai khoản làm tròn đến đồng theo từng dòng. Bảng ở trạng thái cần kiểm tra, chưa dùng cho thanh toán.

## 4. Chạy lại và xác minh

Sau khi cài theo README, chạy ở thư mục repo. Lệnh thứ hai dùng tệp tải từ trang.

```powershell
python -m examples.lots.concrete_trial
python -m servers.local --root .test-concrete --project demo --mode read_only call revit_concrete_review "@rc-B-input.json"
```

Để tạo bảng mẫu, cài openpyxl rồi chạy `python -m examples.lots.concrete_trial --build` và `python -m servers.guide`. Cả hai lệnh chạy ngoại tuyến.

Lượt thử trực tiếp dùng `revit_send_code_to_revit` để tạo tạm các đối tượng và gọi RollBack ở tài liệu thử. Gateway ghi `committed` và `dynamic_code_unverified`, nhật ký thay đổi chỉ ghi Create Storage trên tài liệu phụ tạo từ mẫu kết cấu đã đóng. Đã đối chiếu riêng tài liệu đích. Dấu kiểm mô hình giữ nguyên, `revit_get_element_details` trả 0/16 ID theo dõi gồm cả Type. Một lượt đọc API độc lập xác nhận cả năm nhóm trở về 0, tài liệu chưa sửa. Không lưu RVT. Các ID trong bản ghi chỉ dùng tái hiện phép đo.
