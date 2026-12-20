# Đối chiếu bảng thống kê cốt thép (BBS) từ hai phiên bản mô hình Revit

[Mở bảng và hình thanh](../index.html#bbs) · [Checklist bàn giao cho QS](bbs-handover.md) · [Skill thống kê thép](../skills/rebar-bbs/SKILL.md)

Để đối chiếu thép tồn kho, dùng `bbs_stock_review` và hướng dẫn KHO-THEP.md trong gói mẫu. Bảng BBS gốc giữ phương án mua toàn bộ làm mốc.

## 1. Bắt đầu công việc

Nói “Tôi là QS. Lập BBS từ bản trích Revit B, so với A và kiểm phương án cắt cây”. Khi cần đọc trực tiếp, nói rõ “trên Revit đang mở”. Kiểm phạm vi trước khi lấy số liệu. AI ưu tiên RevitBridge cho tài liệu đang mở. Công cụ `revit_bbs_review` của Hub chỉ xử lý bản trích, không mở RVT hoặc ghi vào mô hình.

Trước khi dùng dữ liệu dự án, xác minh mã cấu kiện, Mark ổn định, danh sách tầng, đơn vị, hạn chốt, nguồn đơn giá nếu có và yêu cầu đo của hợp đồng. Nếu mỗi bản dùng quy tắc đánh số khác nhau, cần bảng nối đã kiểm. Không so hai tệp theo ID nội bộ.

## 2. Hồ sơ thử nghiệm

Ngày 18/12/2026, phiên điều phối ghim đúng tiến trình Revit 2024.3 qua RevitBridge 2.5.2. Hai lượt dò trên tài liệu phụ đều hoàn tác. Lượt đầu phát hiện đuôi móc vượt biên cột thử, đã loại dữ liệu đó. Sau khi kiểm lại đường tim, tạo hai dự án mẫu độc lập từ mẫu kết cấu cài tại máy. Mỗi dự án có cột C01 và bảy Rebar, gồm một bộ đai đồng đều. Đã lưu, đóng và mở lại từng tệp để trích số liệu. Dữ liệu cả hai lần mở lại khớp trước khi lưu. Gateway trả `unknown` cho đoạn mã đọc động. Kiểm tệp, đối chiếu từng dòng và kiểm tra tài liệu đích được thực hiện riêng.

Cả hai tệp đều dùng tầng tham chiếu 339. Mark T01 đổi ID từ 421967 thành 421972. ID 421967 ở bản B là T02. Mark D01 giữ ID 421973 nhưng tăng từ năm lên bảy đai. Các bản khác nhau ở chiều dài T01 và số đai D01. Tài liệu người dùng đang mở giữ nguyên, không lưu. Bản trích và mã băm hai tệp có trong gói công khai. RVT thử nằm trong thư mục thử cục bộ, không đưa tệp RVT hoặc thông tin máy vào gói mã nguồn.

| Mark | Kiểu thử | Bản B | Đường tim một thanh (mm) | Tổng (kg) |
|---|---|---:|---:|---:|
| D01 | Đai có hai móc 135° | 7 | 2.418,131627 | 9,419 |
| M01 | Thanh có hai móc 90° | 1 | 3.894,81282 | 3,873 |
| T01 | Thanh thẳng nối với T02 | 1 | 2.400 | 3,741 |
| T02 | Thanh thẳng | 1 | 2.150 | 3,351 |
| T03 | Thanh thẳng | 1 | 4.000 | 6,235 |
| T04 | Thanh thẳng | 1 | 4.000 | 6,235 |
| U01 | Thanh chữ U | 1 | 2.900,21282 | 2,884 |

Dùng đường kính danh nghĩa thực đọc 9,5 mm, 12,7 mm và 15,9 mm từ các Type 10M, 13M, 16M. Mã vật liệu A615M-420 quy đổi từ tên vật liệu mẫu. Vai trò chính, đai, phân bố và cặp T01/T02 là quy ước của bài thử. Hình học này dùng để kiểm phần mềm, không phải hồ sơ thiết kế hay hướng dẫn gia công.

## 3. Kiểm độ dài

Đọc các đoạn thẳng và cung tròn từ đường tim, giữ cả phần uốn và móc. Kiểm độ dài từng đoạn bằng hai đầu và điểm giữa, dung sai 0,001 mm. Kiểm liên tục, tiếp tuyến và đồng phẳng. Sơ đồ dùng L cho đoạn thẳng, A cho góc có dấu tương đối với cung đầu tiên và R cho bán kính đường tim. Mỗi hình có tỉ lệ riêng.

- Một đai D01 có năm cung và hai móc. Tổng đường tim bảy đai là 16.926,921389 mm.
- Bước làm tròn trong Revit là 10 mm cho mỗi thanh. Bảy lần 2.420 mm bằng 16.940 mm. Chênh 13,078611 mm so với đường tim. Không thay số đo của mô hình bằng số làm tròn.
- T01 và T02 chồng theo phương dọc 400 mm ở A và 550 mm ở B. Đo trên trục của hai thanh thẳng đơn song song, cùng chủ, mác và đường kính. Mẫu khai giới hạn khoảng cách giữa hai tim là 51 mm để thử trường hợp đúng biên. Đây là giả định riêng của mẫu. Không cộng lại phần chồng hoặc suy ra chiều dài nối yêu cầu.
- Khi xoay thanh xiên, tọa độ làm tròn đến 0,000001 mm. Phép kiểm hướng giới hạn sai số theo chiều dài từng thanh và chặn sin góc lệch trên 0,0001. Trong phần chồng, khoảng cách ngang ngắn nhất có thể thấp hơn đường kính tối đa 0,000002 mm do làm tròn. Dung sai kiểm chiều dài chồng là 0,001 mm. Đây là các ngưỡng xử lý số liệu.
- Khối lượng lý thuyết lấy diện tích tiết diện tròn nhân tổng chiều dài đường tim và khối lượng riêng minh họa 7.850 kg/m³. Làm tròn từng Mark đến 0,001 kg rồi cộng.

## 4. So hai phương án

| Đại lượng | Bản A | Bản B |
|---|---:|---:|
| Số thanh | 11 | 13 |
| Đường tim (mm) | 31.285,683775 | 36.271,947029 |
| Khối lượng (kg) | 32,813 | 35,738 |
| Số cây thép dùng để cắt | 5 | 5 |
| Hao đường cắt (mm) | 33 | 39 |
| Đoạn dư dự kiến (mm) | 27.176 | 22.182 |

Giả định cây dài 11.700 mm, hao 3 mm mỗi nhát, chiều dài cắt minh họa làm tròn lên mm. Bỏ nhát cuối nếu thanh vừa khít cuối cây theo [quy tắc hao](bbs-stock.md). Chỉ ghép cùng mác và đường kính. Tổng chiều dài cắt ở B là 36.279 mm. Cộng 39 mm hao và 22.182 mm dư khớp 58.500 mm đầu vào. Cận dưới theo ba đường kính lần lượt là 2, 1 và 2 cây. Phương án B đạt cận dưới 5 cây. Khi thuật toán hết giới hạn tìm kiếm, chỉ báo phương án khả thi với `optimal=false`. Chưa trừ tồn kho, chưa định giá và chưa kiểm máy gia công.

## 5. Chạy ngoại tuyến

Tải JSON đầu vào từ trang. Sau khi cài theo README, chạy tại thư mục repo.

```powershell
python -m examples.lots.bbs_trial
python -m servers.local --mode read_only --root .test-bbs --project demo call revit_bbs_review "@bbs-B-input.json"
```

Muốn dựng lại Excel, cài openpyxl theo requirements-phase1.txt, chạy `python -m examples.lots.bbs_trial --build`, `python -m examples.lots.bbs_review --build` rồi `python -m servers.guide`. Khi nhập CSV vào bảng tính, chọn kiểu văn bản cho mã và ID để giữ số 0 đầu và ID dài.

## Bằng chứng kiểm lại ở v0.12.0

Phát lại hai bản trích bằng `python -m examples.lots.bbs_review`. Kiểm tra độc lập chiều dài cung uốn từ dây cung và chiều cao cung, từng điểm giữa, liên tục, tiếp tuyến, vị trí đai, góc móc, phần chồng và khối lượng. Tổng Revit cao hơn đường tim 4,316225 mm ở A và 8,052971 mm ở B do bước làm tròn. Một đường tim đại diện và tổng chiều dài không phát hiện được mọi trường hợp hai thanh trong bộ biến thiên bù trừ nhau.

Đã xuất PDF từ hai bản sao chỉ đọc bằng Excel desktop 16.0 build 20625 trên Windows. Sau khi sửa lỗi hai dòng cuối của trang tổng hợp bị tách riêng, mỗi bản có 8 trang tính trên 11 trang PDF. Bảy bảng đầu mỗi bảng một trang. Bảy hình thanh nằm trên bốn trang cuối, ngắt sau dòng 14, 24 và 34. Đã rà nhãn và đường tim trong PDF. Đây là kiểm xuất bản in với thiết lập máy thử. Cần xem lại khổ giấy và tỉ lệ trên máy in đích.

## 6. Hợp đồng bản trích

- `document` là mã chung của hai bản đã xác minh cùng phạm vi. `revision` và `baseline_revision` phân biệt lần sửa. `baseline` lấy toàn bộ `rows` đã kiểm ở bản trước. Khi chưa có bản mốc, dùng null và danh sách rỗng. Công cụ không xác thực được nguồn gốc của một bảng mốc do người dùng tự cung cấp.
- `bars` gồm 1–64 Mark với tối đa 256 thanh. ID đều là chuỗi. Mỗi bộ cần đủ vị trí `offsets_mm` từ gốc của thanh đầu, chỉ nhận bộ đồng nhất đã kiểm từng thanh trước khi trích. Không gộp thanh biến thiên. `segments` chứa 1–32 đoạn của thanh đại diện, a, mid và b theo mm, mid tại tham số giữa đoạn hoặc cung, tối đa sáu số lẻ. Ghi `length_mm` và các độ dài dạng chuỗi thập phân chuẩn không đuôi 0 thừa.
- `hook_ids` ghi hai đầu, null nếu không có móc. `hook_angles_deg` lấy góc nguyên theo độ, 0 nếu không có móc. `revit_total_mm` lấy tổng Revit của Mark. `rounding_mm` chỉ hỗ trợ làm tròn gần nhất từng thanh hoặc 0 nếu không làm tròn. Dừng khi thiếu số đo, bộ có vị trí bị loại, thanh không đồng phẳng, cung trên 180° hoặc khác quy ước.
- Mỗi phần tử của `laps` cần hai Mark `a`, `b`, chiều chồng dọc `overlap_mm` và giới hạn khoảng cách ngang giữa hai tim `max_center_distance_mm`. Hai kích thước là chuỗi thập phân dương theo mm. Giới hạn do người thiết kế khai cho từng cặp, ít nhất bằng đường kính. Không suy giới hạn từ độ gần, không dùng mặc định theo tiêu chuẩn. Với tệp đầu vào cũ, cần bổ sung giới hạn trước khi chạy lại `revit_bbs_review` hoặc `bbs_stock_review`.
- Kiểm khoảng cách vuông góc với trục thanh trên toàn bộ đoạn chồng trong không gian ba chiều. Khoảng cách lớn nhất nằm ở một trong hai đầu đoạn chồng. Nếu vượt giới hạn sau khi bù tối đa 0,000002 mm cho làm tròn tọa độ, công cụ dừng với `BBS_LAP_CENTER_DISTANCE_EXCEEDED`.
- Mỗi cặp trong kết quả `laps` có thêm `measured_center_distance_mm`, khoảng cách tim lớn nhất đo được, làm tròn đến 0,000001 mm sau khi kiểm. Công cụ tính trường này từ hình học, không nhận số đo do người dùng nhập. Trong bảng “Nối chồng”, cột G ghi giới hạn khai báo, cột H ghi số đo. Mẫu T01/T02 có cả hai giá trị bằng 51 mm. Khi hai tim ở xa nhau dù nằm trong giới hạn, đối chiếu đơn vị, cặp Mark và thông số với người thiết kế. Công cụ không đặt trần thiết kế thay họ.
- `stock_mm` và `kerf_mm` nhận số nguyên theo giả định đã chốt. Bàn giao `review_required` cho kỹ sư rà.
