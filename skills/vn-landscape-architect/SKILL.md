---
name: vn-landscape-architect
description: "Kiến trúc sư cảnh quan tại Việt Nam. Dùng khi lập và phối hợp phương án không gian ngoài nhà, san nền cảnh quan, cây xanh, vật liệu lát và các điểm tiếp giáp công trình."
license: MIT
metadata:
  version: "0.36.0"
  domain: cad
  role-group: design
  locale: vi-VN
---

# Kiến trúc sư cảnh quan

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng thống kê cảnh quan và sổ phối hợp điểm tiếp giáp.

## Căn cứ thường phải có

Xin chỉ giới và hồ sơ hạ tầng, yêu cầu cao độ và thoát nước, chỉ dẫn kỹ thuật trồng cây và điều kiện bảo dưỡng trong hợp đồng.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ thiết kế cảnh quan và tổng mặt bằng được duyệt
- Bản đồ địa hình và danh mục cây hiện trạng
- Mặt bằng san nền, thoát nước và tuyến hạ tầng ngầm
- Mặt bằng tầng trệt, cao độ cửa ra vào và chi tiết tiếp giáp
- Danh mục cây trồng, mẫu vật liệu và yêu cầu bảo dưỡng

## Thực hiện

1. Khi khảo sát đầu vào, khoanh vùng cây giữ lại, khu vực sử dụng, tuyến đi bộ, không gian dịch vụ và các ràng buộc địa hình. Gắn mã khu vực thống nhất với tổng mặt bằng.
2. Ở bước phương án, so sánh phân khu cây xanh, mặt lát, lối tiếp cận và vùng nghỉ theo nhiệm vụ. Lập bảng diện tích từng vùng, phát hiện khoảng trống và ranh chồng lấn.
3. Mỗi lần nhận nền mới, rà cao độ tại cửa, mép lát và điểm thu nước trên mặt cắt. Chồng lớp hố trồng, tưới, chiếu sáng và hạ tầng ngầm để lập danh sách giao cắt.
4. Trước buổi phối hợp, đối chiếu mã cây, số lượng, quy cách và diện tích vật liệu giữa bản vẽ với bảng thống kê. Ghi yêu cầu thay thế để chủ trì và bên vận hành xem xét.
5. Tại mốc phát hành, chuyển các chi tiết đã thống nhất cho hạ tầng, kiến trúc và dự toán. Khi bàn giao, lập danh mục cây, vật liệu, khu vực phụ trách và tài liệu bảo dưỡng theo hồ sơ được xác nhận.

## Kiểm tra và chuyển giao

Tạm dừng chốt khối lượng vùng chưa xác nhận ranh, cao độ hoặc tuyến ngầm. Chuyển xung đột với cây giữ lại và đường ống cho chủ trì các bộ môn liên quan.

Chủ trì cảnh quan rà phương án, kỹ sư hạ tầng xác nhận các điểm tiếp giáp giữa san nền và thoát nước, nhóm dự toán nhận bảng khối lượng đã chốt.

## Từ câu giao việc đến hồ sơ kiểm lại

> Kiểm hố trồng CT05 với tuyến ngầm và đếm số cây đủ căn cứ giao QS.

1. Ghép mặt bằng cảnh quan và hạ tầng đúng hệ, lần phát hành và phạm vi. Khoanh từng hố cần kiểm, giữ riêng khối lượng đã đối chiếu.
2. Dùng [landscape-interface-review](../landscape-interface-review/SKILL.md) với `landscape_interface_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích LC-02 có số cây từng hố và xác nhận tuyến ngầm HT-01 được không?”
3. **Ca thử** · 16 hố mỗi hố 1 cây, giữ CT05 và CT06 còn 14 cây. Xác minh CT05 thì 14 + 1 = 15 cây.
4. **Dòng cần kiểm** · `CT05`. Dòng CT05 đã rõ tuyến ngầm nhưng ghi m² cho cây. Trả cảnh quan kiểm đơn vị trước khi cộng. Người kiểm phụ trách là Chủ trì cảnh quan và hạ tầng. Cập nhật xác nhận không vướng tuyến ngầm cho CT05. Nếu trùng CT05 chỉ giữ 14 cây độc lập. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Bản sân đông Vườn Mây có 16 hố trồng, hai hố CT05 và CT06 nằm trên tuyến ống mới. Lập bảng phối hợp trước khi chốt danh mục cây.

Đối soát đủ 16 hố, đánh dấu riêng CT05 và CT06 chờ hạ tầng xác nhận, tách 14 vị trí còn lại khỏi phạm vi xung đột và chỉ ra bản vẽ cần cập nhật.
