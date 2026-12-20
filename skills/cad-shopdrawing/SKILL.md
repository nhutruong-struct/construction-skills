---
name: cad-shopdrawing
description: "AutoCAD · Lập nháp shopdrawing chi tiết từ các đoạn LINE mặt bằng 2D do AutoCADBridge hoặc DXF cung cấp. Xếp hình theo tỷ lệ, đặt mã chi tiết, ghi chuỗi kích thước X/Y, kiểm tổng, sai lệch và lề giấy. Chỉ đọc bản trích theo mm."
license: MIT
metadata:
  version: "0.36.0"
  domain: cad
  locale: vi-VN
---

# AutoCAD · Triển khai bản vẽ chi tiết

Dùng `cad_shopdrawing` để lập **bản nháp chờ kiểm** cho một tờ giấy. Công cụ nhận dữ liệu số đã trích, không mở DWG, không tạo tệp hay gửi lệnh CAD.

## 1. Chọn đúng phần mặt bằng

1. Đối chiếu mã bản vẽ, lần sửa, phạm vi được giao và người kiểm. Với AutoCADBridge, kiểm PID (mã tiến trình), mã tài liệu, tab Model và đơn vị qua thông tin bản vẽ. Đọc đối tượng theo vùng hoặc lớp được phép, lấy handle (mã đối tượng) cùng hai đầu LINE. Đối chiếu tài liệu trước và sau khi đọc, đủ các trang kết quả. Với DXF đã được phép trích, kiểm phiên bản, đơn vị và lấy các đoạn trong Model Space.
2. Dùng hệ tọa độ chung WCS trên cùng mặt phẳng XY. Chỉ tách đường bao đa tuyến kín thành các cạnh thẳng khi đã xác minh không có cung. Giữ khóa truy vết về handle gốc và chỉ số cạnh. Dừng khi chưa rõ đơn vị, nguồn đổi lần sửa, thiếu đoạn, có phần khuất trong khối hoặc tệp tham chiếu chưa được kiểm. Không tự nối khe hở, làm tròn hoặc suy mm từ bản vẽ chưa đặt đơn vị.
3. Lấy kích thước từng đoạn, kích thước tổng và dung sai từ bảng hoặc bản đối chứng được giao. Tránh dùng chính số đo hình học để tự xác nhận. Nếu thiếu căn cứ, liệt kê số liệu còn thiếu cho người phụ trách.

## 2. Chuẩn bị một lô nhỏ

Xem [ca giả định CT-01](examples/case.json). Chỉ truyền phần `input`. Mọi trường đều bắt buộc. Mã bắt đầu bằng chữ hoặc số ASCII, sau đó được thêm dấu gạch ngang hoặc gạch dưới. Không truyền đường dẫn, lệnh hay nội dung nhúng.

| Trường | Dữ liệu cần chuẩn bị |
|---|---|
| `source`, `revision` | Mã nguồn và lần sửa, mỗi mã tối đa 64 ký tự |
| `units`, `tolerance_mm` | `mm` và dung sai tuyệt đối từ 0 đến 10 mm. Các giá trị mm có tối đa ba chữ số thập phân |
| `paper` | `width_mm`, `height_mm` từ 50 đến 2.000 mm, `margin_mm` đều bốn phía từ 0 đến 100 mm, còn diện tích hữu dụng. `scale` là mẫu số nguyên 1–500, ví dụ 20 cho tỷ lệ 1/20 |
| `details` | 1–6 chi tiết, mỗi `code` tối đa 16 ký tự, duy nhất trên tờ |
| `details[].lines` | 3–12 đoạn mỗi chi tiết. Mỗi `id` tối đa 24 ký tự và duy nhất trong chi tiết. `start`, `end` là điểm có `x`, `y` trong khoảng ±10.000.000 mm. `kind` là `outline` cho đúng một vòng kín, `feature` cho nét bên trong |
| `details[].x`, `details[].y` | Chiếu tất cả đầu mút lên từng trục, gộp mốc trùng và xếp tăng dần. `parts_mm` có một trị số đối chứng dương cho mỗi khoảng liên tiếp. `total_mm` là trị số tổng độc lập, mỗi số tối đa 20.000.000 mm |

## 3. Đọc phương án và dựng minh họa

- Công cụ ghép đường bao kể cả khi LINE đảo chiều hoặc lộn thứ tự. Mỗi phần tử `details` trả lại `code`, diện tích `area_mm2` và chu vi `perimeter_mm` của vòng ngoài. Nét trong không bị trừ diện tích. Giữ `id` khi đối chiếu `length_mm` từng đoạn với nguồn.
- Gốc giấy ở góc dưới trái, X sang phải, Y lên trên. Mỗi điểm giấy bằng `paper_origin + (điểm WCS − model_origin) / scale`. `model_origin` là góc dưới trái hộp bao mô hình. Các điểm còn lại trên phương án đều là **mm giấy**, làm tròn sáu số lẻ. `bounds.min/max` bao gồm vùng ghi kích thước và mã. Xếp theo thứ tự đầu vào từ trái sang phải rồi lên hàng, cách nhau 5 mm.
- Khi dựng DXF minh họa, dùng `lines[].start/end` cho LINE và căn giữa mã `code` tại `title_at`. Với từng trục `chains[].axis`, đặt kích thước tuyến tính theo `parts[]` và `overall`. Nếu chỉ có một đoạn, vẽ riêng `overall` để tránh chồng chữ. `p1`, `p2` là chân đường gióng, `base` nằm trên đường kích thước, góc 0° cho X và 90° cho Y. Dùng `measured_mm` để ghi số thực hoặc đặt hệ số đo bằng `scale` rồi đọc lại trị số. Không chia tọa độ giấy lần nữa.

**Kiểm nhanh ca giả định.** CT-01 là tấm chữ L có nét chia B1. Kích thước X bằng 1.200 + 1.800 + 1.800 = 4.800 mm, Y bằng 1.800 + 1.200 = 3.000 mm. Ở tỷ lệ 1/20, A1 dài 240 mm trên giấy, diện tích thực 12.240.000 mm². Đổi hai số X đầu thành 1.202 và 1.798 thì tổng vẫn đúng nhưng hai đoạn lệch −2 và +2 mm, vượt dung sai 0,5 mm.

## 4. Kiểm tra và điểm dừng

1. Nếu báo lỗi dữ liệu, đối chiếu bản trích trước khi tính lại. `OPEN_OR_BRANCHED`, `MULTIPLE_OUTLINES`, `OUTLINE_INTERSECTION` báo vòng hở, rẽ nhánh, nhiều vòng hoặc tự giao. `X_STATION_COUNT` hoặc `Y_STATION_COUNT` báo sai số lượng đoạn đối chứng. Không bỏ đoạn để ép khớp.
2. Rà `issues` từng mã. Theo X và Y, `delta_mm` bằng số đo trừ số đối chứng cho từng đoạn và tổng. `sum_delta_mm` bằng tổng đo trừ tổng các đoạn đối chứng. `closure_mm` bằng tổng các đoạn đối chứng trừ trị số tổng độc lập. Trị tuyệt đối lớn hơn dung sai lần lượt sinh `PART_DEVIATION`, `TOTAL_DEVIATION`, `SUM_DEVIATION`, `CLOSURE` với tiền tố trục.
3. `FEATURE_OUTSIDE` báo nét vượt vòng, `FEATURE_CONFLICT` báo giao cắt, chồng nét hoặc nút chưa tách. `X_TEXT_CONFLICT` và `Y_TEXT_CONFLICT` ước lượng thiếu chỗ cho chữ 2,5 mm mỗi ký tự và hai đầu mũi tên 2 mm mỗi bên. `OUT_OF_FRAME` báo vượt lề. Rà lại nét, tỷ lệ, thứ tự hoặc tách tờ theo phạm vi được giao. Công cụ không tự xoay, tối ưu khổ, trừ khung tên, xử lý lỗ rỗng hay kiểm phông chữ thực.
4. Với `status=hold`, giữ tọa độ để tra lỗi và dừng. Với `review_required`, bàn giao mã nguồn, lần sửa, tỷ lệ, nháp và kết quả đối chiếu cho người kiểm. Rà lại vị trí chữ, khung tên, lớp, kiểu kích thước và số đo trên bản dựng. `write_allowed` luôn là `false`. Chỉ chuyển sang thao tác đã được giao quyền riêng sau khi kiểm và xác minh lại đích. Không tự ghi, duyệt hay phát hành.
