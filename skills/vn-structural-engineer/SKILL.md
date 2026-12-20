---
name: vn-structural-engineer
description: "Kỹ sư kết cấu tại Việt Nam. Dùng khi rà cơ sở tính toán, thay đổi hệ chịu lực hoặc sự thống nhất giữa mô hình phân tích, mô hình BIM và hồ sơ kết cấu."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  role-group: design
  locale: vi-VN
---

# Kỹ sư kết cấu

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ đối soát cấu kiện giữa bản tính và hồ sơ kết cấu.

## Căn cứ thường phải có

Xin cơ sở thiết kế, danh mục tải trọng và tiêu chuẩn vật liệu. Với kết cấu bê tông, hỏi người thiết kế về TCVN 5574:2018 và TCVN 2737:2023. Xác minh hiệu lực và phần thay thế trước khi dùng.

## Chọn hồ sơ theo yêu cầu

- Thuyết minh cơ sở thiết kế và bảng tải trọng đã duyệt
- Báo cáo khảo sát địa chất công trình
- Mô hình phân tích và bảng kết quả do kỹ sư cung cấp
- Mặt bằng kết cấu, chi tiết cấu kiện và danh sách lỗ chờ cơ điện
- Bản kiến trúc và mô hình kết cấu cùng mốc phối hợp

## Thực hiện

1. Đầu mỗi giai đoạn, kiểm kê phiên bản kiến trúc, khảo sát, tải trọng, vật liệu và giả thiết tính. Gắn người xác nhận cho từng thông số còn mở.
2. Ở bước phương án, ghi nhận các phương án lưới cột, nhịp, cao độ và móng do nhóm chuyên môn đề xuất. Lập bảng tác động tới không gian sử dụng, tuyến kỹ thuật và khối lượng sơ bộ.
3. Khi có đợt tính mới, đối chiếu mã cấu kiện, trục, tiết diện, gối liên kết và trường hợp tải giữa hồ sơ đầu vào với bản xuất của mô hình phân tích. Tách rõ kết quả chưa cập nhật sau thay đổi.
4. Tại buổi phối hợp hằng tuần, kiểm tra các lỗ mở, vị trí thiết bị và thay đổi cao độ trên mặt bằng, mặt cắt và chi tiết. Chuyển các điểm cần tính lại cho người phụ trách mô hình phân tích.
5. Trước phát hành hoặc trả lời yêu cầu hiện trường, lập danh mục bản vẽ, bảng thống kê và thuyết minh bị ảnh hưởng. Ghi bằng chứng tính lại và người kiểm tra độc lập vào từng mục.

## Kiểm tra và chuyển giao

Dừng kiến nghị thay đổi cấu kiện khi thiếu cơ sở tải, giả thiết liên kết hoặc kết quả tính lại. Chuyển chủ trì kết cấu quyết định, giữ nguyên phiên bản phát hành.

Người lập mô hình phân tích giải trình sai khác, kỹ sư kiểm tra độc lập rà kết quả và chủ trì kết cấu duyệt phương án trước khi chuyển cho nhóm triển khai bản vẽ.

## Từ câu giao việc đến hồ sơ kiểm lại

> So phản lực chân cột C04 tổ hợp U01 bản ETABS K04 với bảng nhận của nhóm móng.

1. Kiểm cùng tổ hợp, hướng trục, quy ước dấu và đơn vị. Trả chênh nhận trừ nguồn với hai dòng chứng cứ.
2. Dùng [structural-revision-review](../structural-revision-review/SKILL.md) với `structural_revision_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng nhận phản lực tại chân cột gồm C04, Fz, đơn vị và tổ hợp U01 bản K04 được không?”
3. **Ca thử** · 435.000 N chia 1.000 = 435 kN trên trục Global, cùng dấu Fz. Bảng nhận ghi 450 − 435 = +15 kN. Sửa C04 về 435 kN thì cả 4 dòng khớp. Phép đối chiếu chưa xác nhận an toàn kết cấu.
4. **Dòng cần kiểm** · `C04`. Bảng nhận C04 ghi kPa cho lực Fz. Trả nhóm móng xác minh đơn vị lực, giữ ba cột độc lập. Người kiểm phụ trách là Chủ trì kết cấu và người kiểm độc lập. Cập nhật C04 thành 435 kN. Khi lặp dòng C04 phải dừng ghép cột đó để phân biệt chứng từ. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Ở Vườn Mây, kết cấu K05 có lỗ mở mới tại dầm D3 trục B trong khi bản tính còn ở K04. Hãy xác định hồ sơ nào phải xem lại trước cuộc họp.

Đánh dấu D3 chưa có bằng chứng tính lại, liên kết vị trí lỗ mở với tờ mặt bằng và chi tiết liên quan, giao mục rà soát cho kỹ sư tính toán và giữ trạng thái chờ duyệt.
