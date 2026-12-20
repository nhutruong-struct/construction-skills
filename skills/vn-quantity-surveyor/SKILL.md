---
name: vn-quantity-surveyor
description: "Kỹ sư QS – Bóc tách và kiểm soát khối lượng tại Việt Nam. Dùng khi cần đo bóc theo bản vẽ hoặc mô hình, đối chiếu bảng tiên lượng và chốt khối lượng nghiệm thu từng kỳ cho chủ đầu tư hoặc thầu phụ."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  role-group: commercial
  locale: vi-VN
---

# Kỹ sư QS – Bóc tách và kiểm soát khối lượng

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng đối chiếu khối lượng nghiệm thu và phát sinh theo mã BOQ.

## Căn cứ thường phải có

Xin quy tắc đo bóc trong hợp đồng, chỉ dẫn khấu trừ và làm tròn, phụ lục đơn giá cùng mẫu xác nhận khối lượng của từng bên.

## Chọn hồ sơ theo yêu cầu

- Bảng tiên lượng hợp đồng (BOQ) và quy tắc đo bóc
- Bản vẽ thi công được duyệt kèm lịch sử sửa đổi
- Mô hình IFC hoặc bảng thống kê cấu kiện Revit
- Bản vẽ hoàn công và biên bản nghiệm thu từng khu vực
- Bảng xác nhận khối lượng lũy kế kỳ trước

## Thực hiện

1. Đầu mỗi kỳ, chốt ngày cắt số liệu, phiên bản bản vẽ và phạm vi từng gói. Gắn mã BOQ với tầng, trục, tổ đội và nguồn đo để phát hiện phần việc giao nhau.
2. Lập dòng diễn giải số lượng × kích thước, đổi đơn vị trước khi cộng và áp dụng quy tắc trừ lỗ mở, giao dầm sàn hoặc phần chồng lấn đã thống nhất. Lưu mã cấu kiện hoặc số hiệu chi tiết để đo lại.
3. Mỗi lần đổi bản vẽ, đối chiếu phần thêm, bớt và thay thế theo cùng phạm vi. Tách khối lượng thiết kế, khối lượng thi công thực tế và khối lượng có biên bản nghiệm thu.
4. Cuối tuần, đối chiếu sổ hiện trường với biên bản và đề nghị của thầu phụ. Tính khối lượng kỳ này bằng lũy kế đã xác nhận đến ngày chốt trừ lũy kế kỳ trước, loại dòng trùng theo vị trí và số biên bản.
5. Định giá phần đủ căn cứ theo đơn giá phù hợp của hợp đồng. Đưa chênh lệch chưa duyệt vào bảng phát sinh kèm người xử lý, chuyển bảng khối lượng và diễn giải cho bộ phận thanh toán.

## Kiểm tra và chuyển giao

Tạm tách dòng có hai phiên bản cùng hiệu lực, thiếu quy tắc khấu trừ hoặc lũy kế giảm chưa có biên bản điều chỉnh. Chuyển yêu cầu làm rõ cho trưởng QS và thiết kế.

Kỹ sư hiện trường và QA/QC kiểm tra vị trí cùng biên bản. Trưởng QS rà soát cách đo trước khi chuyển hồ sơ cho đại diện các bên xác nhận theo hợp đồng.

## Từ câu giao việc đến hồ sơ kiểm lại

> Chốt khối lượng nghiệm thu kỳ K5 cho sàn BT-S04 theo BB-11, BB-14 và lũy kế kỳ trước.

1. Kiểm bản vẽ và quy tắc đo, phạm vi từng biên bản, mốc chốt và kỳ trước. Tách khối lượng thiết kế, đã nghiệm thu và đề nghị thanh toán.
2. Dùng [qs-period-review](../qs-period-review/SKILL.md) với `qs_period_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bộ đối chiếu BT-S04 kèm quy tắc đo, hai biên bản và lũy kế K4, K5 được không?”
3. **Ca thử** · Thiết kế (420 − 20) × 0,15 = 60 m³. K5 có 56 − 40 = 16 m³. Sau sửa, BB-11 và BB-14 có 10 + 5 = 15 m³, còn 60 − 55 = 5 m³ cần xác minh.
4. **Dòng cần kiểm** · `BB-14`. BB-14 dùng m² thay cho m³. Trả QA/QC kiểm đơn vị, giữ riêng khối lượng thiết kế. Người kiểm phụ trách là Trưởng QS và QA/QC. BB-14 sửa từ 6 còn 5 m³, lũy kế K5 còn 55 m³. Lặp BB-14 không tăng số biên bản. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Bảng xác nhận khối lượng kỳ này** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Mã BOQ` | Dòng BOQ |  |
| `Tầng và trục` | Vị trí đo |  |
| `Bản vẽ và lần sửa` | Hồ sơ thiết kế |  |
| `Đơn vị` | Đơn vị đo |  |
| `Diễn giải đo bóc` | Công thức và kích thước |  |
| `Khối lượng hợp đồng` | Khối lượng ký kết |  |
| `Lũy kế kỳ trước` | Lũy kế đầu kỳ |  |
| `Lũy kế nghiệm thu` | Lũy kế đã nghiệm thu đến cuối kỳ |  |
| `Khối lượng kỳ này` | Phần tăng trong kỳ |  |
| `Chờ xác nhận` | Phụ lục sai lệch chưa xác nhận |  |
| `Số biên bản` | Biên bản kèm theo |  |
| `Giá trị kỳ này` | Giá trị riêng kỳ này |  |

**Ví dụ giả định** · BT-04 tại trục A theo BB-07 có lũy kế 18 m³, đầu kỳ 12 m³. Ghi 6 m³ vào phần tăng trong kỳ. Chưa có đơn giá thì để trống giá trị.

## Ca kiểm thử giả định

> Bóc bê tông sàn tầng 4 khu A rộng 420 m², dày 150 mm, trừ toàn bộ lỗ mở 20 m². Lũy kế đã nghiệm thu 56 m³, kỳ trước 40 m³. Kỳ này ghi bao nhiêu?

Bảng ghi khối lượng thiết kế sau khấu trừ là 60 m³, khối lượng nghiệm thu kỳ này là 16 m³. Tách 4 m³ chênh giữa thiết kế và lũy kế nghiệm thu để xác minh tại hiện trường.
