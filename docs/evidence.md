# Kiểm chứng từ, điểm đo, tệp và kỳ chốt

[Mở trang thực hành](../index.html#reviews) và chọn **Khi số liệu không khớp hồ sơ**. Đây là tám ca giả định ngoài bộ 216 ca, tái hiện trên mã nguồn đã đóng gói ở v0.26.0 rồi chạy lại với bản mới. Khi thiếu bằng chứng, ô trống trong Excel hoặc `null` trong JSON có nghĩa là chưa kết luận. Không thay bằng số 0.

| Ca | Vấn đề cần kiểm | Kết quả đối chiếu và người nhận |
|---|---|---|
| E01 | WK-B4 ghi 132 m², bản phát hành ghi 32 m² gồm 4 m² sửa | Đội trưởng làm rõ chênh lệch. Giữ 8 giờ công. Chưa cộng 128 hay 28 m² |
| E02 | CV-18 ghi 118 chuyến, chứng từ ghi 18 | Nhân viên phụ trách đối chiếu lại phiếu. Giữ riêng 5 giờ làm, 2 giờ chờ, 1 giờ bảo trì |
| E03 | BO-11 sửa 7 thành 8 thanh trên bảng làm việc | Vẫn truy được chênh −1 thanh theo phiếu gốc. Tổ sắt và kho cần phiếu đếm lại |
| E04 | Phiếu đo của LOT-9 gắn vào T01 vòng 2 của LOT-1 | QA/QC xem lý do loại. BB-11 không thay cho phép đo bắt buộc |
| E05 | Gắn trạm T99 và ngày 04/03/2080 vào P7 | Giữ chênh tọa độ. Trắc đạc bổ sung sổ đợt đo trước khi bàn giao |
| E06 | Cùng tên tệp P01 và R2, hai dấu SHA-256 khác nhau | Quản lý BIM yêu cầu bản sao đã kiểm. Danh mục P02 vẫn khớp |
| E07 | Chỉ có 100 m² làm trong W31, thiếu lịch sử W30 | Kỹ sư tiến độ tạm giữ lũy kế và phần còn lại. Đủ nguồn W30 là 600 m² thì kiểm 700/1.000 m², còn 300 m² |
| E08 | WO-12 còn mở, hạn tháng 6 | Bàn giao WO-11 và WO-12 cho ca trực. Tháng 7 vẫn có 9/11 phiếu đúng hạn |

## Chạy lại trong thư mục mới

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -X utf8 -m examples.workbench.evidence --output .qa/kiem-nguon-01
& $py -B -X utf8 -m examples.workbench.trial --packet .qa/kiem-nguon-01/E01/packet.json --output .qa/doi-chieu-01
```

Lệnh đầu kiểm lại toàn bộ ca trong kho thử tách riêng và đối chiếu dữ liệu trang với kết quả Hub. Mở `result.json` để đọc `rows`, `data`, `summary` và `trace.sources`. Mở `review.csv` và bảng Excel nếu máy có thư viện. Khi tải từ trang, dùng tệp `E01.packet.json` làm đối số cho `--packet`. Thay E01 bằng mã cần kiểm. Mỗi lần xuất dùng thư mục mới.

- [Chứng từ hiện trường và lịch sử thay thế](evidence-field.md) giải thích kiểm tệp, kiểm dòng, lần sửa và phiếu khác lô.
- [Sổ đo và bản sao tệp bàn giao](evidence-design.md) nêu giới hạn khi mới khớp danh mục hoặc tọa độ.
- [Lịch sử thi công và phiếu tồn](evidence-period.md) tách thời gian báo cáo, lũy kế và công việc chưa xong.

Các mã kiểm tra đối chiếu đúng bản dữ liệu đã nhận. Việc xác nhận tính xác thực, quyền sử dụng và duyệt bản thay thế thuộc người có trách nhiệm tại dự án. Không mở tệp công trình hoặc kết nối ứng dụng từ bài thử này.
