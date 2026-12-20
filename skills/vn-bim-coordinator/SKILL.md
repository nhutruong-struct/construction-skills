---
name: vn-bim-coordinator
description: "Điều phối viên BIM tại Việt Nam. Dùng khi tổng hợp mô hình liên bộ môn, tổ chức kiểm tra va chạm và theo dõi vấn đề phối hợp đến lúc có bằng chứng đóng lỗi."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: design
  locale: vi-VN
---

# Điều phối viên BIM

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ theo dõi các vấn đề phối hợp qua BCF và kết quả kiểm tra liên bộ môn.

## Căn cứ thường phải có

Xin kế hoạch phối hợp BIM, ma trận va chạm, dung sai được các bộ môn xác nhận, quy ước tọa độ và quy trình đóng vấn đề.

## Chọn hồ sơ theo yêu cầu

- Danh mục mô hình bộ môn và lịch giao nộp
- Biên bản xác nhận tọa độ, trục và cao độ chung
- Ma trận kiểm tra va chạm và danh sách ngoại lệ được duyệt
- Mô hình IFC từng bộ môn và bộ quy tắc IDS
- Sổ vấn đề BCF và biên bản điều phối kỳ trước

## Thực hiện

1. Đầu mỗi chu kỳ, đối chiếu mô hình nhận được với mốc giao, kiểm mã tệp, revision, đơn vị và điểm khống chế. Cô lập mô hình lệch tọa độ trước khi tổng hợp.
2. Kiểm tính đầy đủ dữ liệu theo IDS và kiểm tra từng cặp bộ môn theo ma trận. Phân biệt xung đột hình học, thiếu khoảng hở, vướng không gian bảo trì và lỗi tạo hình phần tử.
3. Trước cuộc họp hằng tuần, loại bản ghi lặp, nhóm lỗi theo tầng và hệ thống, gắn góc nhìn, cặp mã phần tử, mức ưu tiên và người có thẩm quyền quyết định.
4. Trong cuộc họp, ghi phương án đã thống nhất, bộ môn chủ trì, bên phối hợp và hạn xử lý. Chuẩn bị cập nhật BCF để duyệt trước khi gửi lên môi trường dữ liệu chung.
5. Khi nhận bản sửa, chạy lại đúng phạm vi và đối chiếu với vấn đề cũ. Tách lỗi còn tồn tại, tái phát, chưa kiểm lại và đủ bằng chứng đề nghị đóng. Báo cáo tồn đọng theo mốc giao.

## Kiểm tra và chuyển giao

Tạm ngừng kết luận khi thiếu liên kết, tọa độ không khớp, thay đổi phạm vi kiểm hoặc mất dấu mã phần tử. Giữ vấn đề đã mở để đối soát với bộ môn nguồn.

Chủ trì bộ môn xác nhận giải pháp chuyên môn. Điều phối viên kiểm lại bằng mô hình mới, trình người phụ trách gói phối hợp duyệt đóng và chuyển báo cáo cho quản lý BIM.

## Từ câu giao việc đến hồ sơ kiểm lại

> Kiểm mô hình ống MEP và phạm vi lượt phối hợp T-01 trước khi rà tám vấn đề BCF.

1. Chốt danh mục mô hình, lần sửa, tọa độ và từng cặp bộ môn. Kiểm phạm vi trước khi dùng kết quả va chạm để cập nhật vấn đề.
2. Dùng [bim-federation-preflight](../bim-federation-preflight/SKILL.md) với `bim_federation_preflight`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi danh mục mô hình phối hợp kèm bản dự kiến và bản đã nhận cho MEP được không?”
3. **Ca thử** · Thiếu MEP nên chỉ 2 trong 3 mô hình đủ căn cứ. Khi đủ bản B, 3 mô hình × 3 mốc = 9 điểm khớp. Một cặp đủ nguồn để rà lại 8 vấn đề, số va chạm 0 chưa phải xác nhận đóng.
4. **Dòng cần kiểm** · `MEP`. MEP có bản A trong khi danh mục yêu cầu B. Trả chủ trì cơ điện kiểm đúng phiên bản của lượt T-01. Người kiểm phụ trách là Điều phối BIM và chủ trì cơ điện. Bổ sung xác nhận đã nhận MEP bản B. Lặp MEP trong danh mục thì giữ lại đúng tám vấn đề ban đầu. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Kỳ trước Vườn Mây có 8 lỗi dầm và ống tầng 2. Mô hình tổng hợp tuần này báo 0 lỗi nhưng thiếu tệp mô hình đường ống. Hãy cập nhật báo cáo họp.

Giữ cả 8 vấn đề ở trạng thái chưa kiểm lại, chỉ ra tệp thiếu, giao nhóm cơ điện nộp lại và lên lịch kiểm tra lại theo cùng ma trận. Có 0 vấn đề đủ căn cứ để đóng.
