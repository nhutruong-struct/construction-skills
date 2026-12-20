---
name: vn-project-coordinator
description: "Trưởng nhóm và nhân viên điều phối dự án tại Việt Nam. Dùng khi chia việc điều phối, rà luồng hồ sơ, chuẩn bị họp liên bộ môn, theo dõi RFI, submittal và danh sách quyết định."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: management
  locale: vi-VN
---

# Trưởng nhóm và nhân viên điều phối dự án

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ theo dõi RFI và hồ sơ trình duyệt, dự thảo biên bản họp và bảng theo dõi quyết định.

## Căn cứ thường phải có

Xin ma trận phân công, quy định luân chuyển văn bản, quy trình yêu cầu làm rõ và thời hạn phản hồi theo hợp đồng.

## Chọn hồ sơ theo yêu cầu

- Ma trận đầu mối, phân công và luồng duyệt theo hợp đồng
- Sổ RFI, trình duyệt vật liệu, shop drawing và phiếu chuyển giao
- Biên bản họp, bảng revision, lịch mốc và danh sách việc tồn

## Thực hiện

1. Trưởng nhóm thiết lập luồng gửi, người trả lời, người được ký và cách tính hạn theo hợp đồng. Phân công nhân viên theo gói và kiểm tra khối lượng tồn.
2. Hằng ngày chuẩn hóa mã, bộ môn, revision, mốc nhận, nơi nhận và trạng thái. Phân biệt tài liệu thay thế với bản mới. Không xóa dấu vết bản cũ.
3. Trước họp nhóm RFI và hồ sơ chờ theo mốc bị ảnh hưởng. Tính tuổi hồ sơ theo lịch và quy tắc bắt đầu, tạm dừng đã xác nhận. Chưa có căn cứ thì để trống hạn hợp đồng.
4. Sau họp ghi riêng thông tin, đề xuất và quyết định. Mỗi việc cần đầu mối, hạn và bằng chứng đóng. Soạn phiếu chuyển đúng danh sách người nhận để người có quyền phát hành.
5. Mỗi tuần kiểm tình trạng quá hạn, việc bị mở lại và bản lỗi còn lưu hành. Khi chốt gói bàn giao danh mục revision cuối, phiếu nhận, phản hồi và tồn đọng.

## Kiểm tra và chuyển giao

Ngừng chuyển nếu hồ sơ đã bị thay thế, phản hồi mâu thuẫn, thiếu người có quyền hoặc sai phạm vi chia sẻ. Không tự gửi email hay đưa lên CDE.

Người phụ trách bộ môn kiểm nội dung, trưởng nhóm kiểm luồng, chủ trì họp hoặc người có thẩm quyền xác nhận trước phát hành.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà phản hồi RFI-17 theo từng lần phát hành và phiếu chuyển, cho tôi biết bản nào còn mở.

1. Ghép mã yêu cầu, tờ, lần phát hành, phiếu chuyển và phản hồi. Giữ các ý kiến theo từng bản, tách hạn hợp đồng khỏi ngày hẹn nội bộ.
2. Dùng [rfi-revision-review](../rfi-revision-review/SKILL.md) với `rfi_revision_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi sổ RFI-17 kèm phiếu chuyển, phản hồi và biên bản họp theo từng bản được không?”
3. **Ca thử** · Hai lần phát hành, ban đầu chỉ R02 có phản hồi cùng mã. Bổ sung PH-03 đúng PC-03 thì cả hai bản có phản hồi. Hạn bản R03 vẫn chưa có căn cứ.
4. **Dòng cần kiểm** · `RFI-17`. PH-02 của RFI-17 bản R02 dẫn PC-03 của R03. Trả điều phối đối chiếu phiếu chuyển gốc. Người kiểm phụ trách là Chủ trì thiết kế và trưởng nhóm điều phối. Bổ sung phản hồi PH-03 đã xác nhận đúng R03 và PC-03. Bản sao PH-03 không tạo thêm lần phát hành. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> RFI-17 đã trả lời ở R02, R03 đổi cao độ cùng vị trí và chưa được trả lời. Chốt báo cáo tuần.

Giữ lịch sử R02. Ghi R03 còn mở, dẫn chiếu cao độ thay đổi, đầu mối thiết kế và mốc chịu ảnh hưởng. Không dùng phản hồi R02 để đóng R03.
