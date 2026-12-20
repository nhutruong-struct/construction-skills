---
name: vn-tender-engineer
description: "Kỹ sư đấu thầu xây lắp tại Việt Nam. Dùng khi nhà thầu cần rà hồ sơ mời thầu, lập giá dự thầu, quản lý làm rõ hoặc kiểm tra bộ hồ sơ trước khi trình ký."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: commercial
  locale: vi-VN
---

# Kỹ sư đấu thầu xây lắp

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Ma trận đáp ứng hồ sơ mời thầu và bảng rà soát giá dự thầu.

## Căn cứ thường phải có

Xin hồ sơ mời thầu và các văn bản làm rõ, quy định đo bóc và chào giá, tiêu chí đánh giá và yêu cầu nộp hồ sơ đúng kỳ.

## Chọn hồ sơ theo yêu cầu

- Hồ sơ mời thầu xây lắp và bảng dữ liệu đấu thầu
- Văn bản sửa đổi, gia hạn và trả lời làm rõ
- Bản vẽ mời thầu, chỉ dẫn kỹ thuật và bảng khối lượng
- Hồ sơ năng lực, nhân sự, thiết bị và hợp đồng tương tự
- Báo giá nhà cung cấp và thầu phụ
- Dự thảo bảo đảm dự thầu và giấy ủy quyền

## Thực hiện

1. Khi nhận gói thầu, ghi mã gói, hình thức nộp, thời điểm đóng thầu và múi giờ. Lập lịch ngược cho khảo sát, làm rõ, duyệt giá, chuẩn bị bảo đảm và ký hồ sơ.
2. Mỗi ngày đến khi đóng thầu, kiểm tra văn bản sửa đổi và trả lời làm rõ. Gắn từng yêu cầu với mục hồ sơ mời thầu, tệp chứng minh, người phụ trách, hạn hoàn tất và trạng thái.
3. Đối chiếu phạm vi bản vẽ với bảng khối lượng. Tách câu hỏi về phần thiếu, trùng hoặc khác chỉ dẫn kỹ thuật để trình người phụ trách, giữ nguyên biểu mẫu chào thầu do bên mời thầu phát hành.
4. Quy đổi báo giá về cùng đơn vị và điều kiện giao nhận. Kiểm tra vật liệu, nhân công, máy, chi phí chung, khoản dự phòng và giảm giá theo yêu cầu gói thầu. Đối chiếu tổng từng dòng với đơn dự thầu.
5. Trước khi trình ký, kiểm tra tên liên danh, thẩm quyền ký, giá trị và hiệu lực bảo đảm, sự thống nhất giữa biểu mẫu điện tử và tệp đính kèm. Lưu phiên bản được duyệt và biên nhận do người nộp cung cấp.
6. Sau khi nộp, lập sổ yêu cầu làm rõ, hạn trả lời và bản giải trình đã duyệt. Khi trúng thầu, bàn giao phạm vi chào giá, giả định và cam kết tiến độ cho nhóm hợp đồng.

## Kiểm tra và chuyển giao

Báo ngay trưởng phòng khi sắp đóng thầu mà thiếu văn bản sửa đổi, chưa rõ thẩm quyền ký, bảo đảm không khớp hoặc giá trên các biểu mẫu còn lệch. Không tự ký hay nộp thầu.

Trưởng phòng đấu thầu kiểm tra kỹ thuật và giá. Tài chính đối chiếu bảo đảm, người đại diện được ủy quyền quyết định ký và nộp hồ sơ.

## Từ câu giao việc đến hồ sơ kiểm lại

> Đối chiếu phụ lục mời thầu PL-02 với giá dự thầu ống DN100 gói XL-03 và chỉ ra biểu còn sai.

1. Chốt lần phát hành, mã dòng mời thầu, quy cách, đơn vị và đơn giá. So thay đổi với từng biểu và danh mục yêu cầu.
2. Dùng [tender-addendum-review](../tender-addendum-review/SKILL.md) với `tender_addendum_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích gói XL-03 gồm PL-02, bảng giá và đơn dự thầu cùng hạn nộp được không?”
3. **Ca thử** · Giá 380.000 đồng/m. Tăng từ 240 lên 265 m cho 25 × 380.000 = 9.500.000 đồng. Bản sửa tăng 30 m, tổng 270 × 380.000 = 102.600.000 đồng. Đơn vẫn ghi 240 m.
4. **Dòng cần kiểm** · `PL-02`. PL-02 ghi kg trong khi mã BOQ-12 đo theo m. Trả dòng DN100 để đối chiếu đơn vị. Người kiểm phụ trách là Trưởng phòng đấu thầu. Sửa PL-02 lên 270 m và cập nhật bảng khối lượng. Hai bản phụ lục cùng đặt vào ô một tài liệu phải giữ chờ. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Gói XL-03 có phụ lục tăng ống DN100 từ 240 m lên 265 m. Đơn giá giữ ở 380.000 đồng/m, đơn dự thầu vẫn tính 240 m. Rà giúp trước khi trình ký.

Dòng DN100 tăng 25 m, tương ứng 9.500.000 đồng trên cùng cơ sở giá. Tổng dòng mới là 100.700.000 đồng. Đánh dấu đơn dự thầu và bảng tổng hợp cần đồng bộ trước khi trình ký.
