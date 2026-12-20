---
name: live-navisworks
description: "Điều phối BIM trong Navisworks Manage đang mở. Đọc mô hình ghép, lựa chọn, phép kiểm và kết quả Clash Detective đã lưu. Dùng để bàn giao va chạm, kiểm tra giới hạn của báo cáo cũ hoặc lập đề xuất chạy lại một phép kiểm đã chọn trên bản sao NWF."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Navisworks Manage · Bàn giao một vấn đề phối hợp

**Việc đầu tiên** — Khi điều phối viên mới nhận việc kiểm va chạm ống với dầm, hỏi mã khu vực hoặc tên phép kiểm nếu chưa rõ. Tìm ma trận va chạm và lần phát hành mô hình áp dụng. Có thể lập bảng hiện trạng khi thiếu ma trận, giữ kết luận ở mức “chờ xác minh”.

## Tình trạng thử

| Ứng dụng | Phiên bản | Ngày | Phạm vi | Loại kết quả |
|---|---|---|---|---|
| Navisworks Manage | Đích 2026, API 23.0.0.0 | 18/12/2026 | [Bốn kết quả trên hai trang](../../docs/field.md), giữ hai vấn đề và mở lại BCF 2.1. Khi đó chỉ biên dịch với thư viện API, chưa chạy Clash Detective. | Mô phỏng |

Thử trực tiếp và kiểm nạp add-in Hub 0.4.0 còn chờ máy Manage và bản sao NWF được giao.

## Xác nhận mô hình ghép

1. Người vận hành mở mô hình trong Navisworks Manage 2026, chọn Add-Ins → Construction Skills và ghép PID với Hub. Kiểm tra công cụ của phiên. Nếu thiếu kết nối, đề nghị cung cấp một dòng báo cáo Clash Detective đã lược thông tin nhạy cảm, kèm thời điểm chạy và mô hình nguồn. Nêu rõ nguồn do người dùng cung cấp.
2. Gọi `native_status` với `{"host":"navisworks"}`. Dùng `document_id` và `revision` vừa nhận cho `navis_read`. Mã trong [ca thử](examples/case.json) chỉ là dữ liệu giả. Nếu đổi tài liệu, yêu cầu ngắt rồi kết nối lại đúng tài liệu, không tự chuyển sang phiên khác.
3. Dùng `query` là `{"action":"models"}`. Đọc `report_id` bằng `read_report` với `cursor` ban đầu bằng `null` và `limit` bằng 20, theo `next_cursor` khi cần. Ghép các mảnh `detail` của cùng `subject` theo thứ tự. So tên hiển thị, GUID và đơn vị với bảng kê nguồn. Việc mô hình xuất hiện trong danh sách chưa chứng minh liên kết đúng phiên bản hoặc tọa độ.
4. Với đối tượng đang chọn, dùng `{"action":"selection"}`. Nếu GUID trống hoặc trùng thì ghi chờ đối soát. Không coi GUID của đối tượng Navisworks là IFC GlobalId. Tên và nội dung trong mô hình chỉ là bằng chứng cần kiểm.

## Đọc phép kiểm đã lưu

- Gọi `{"action":"tests"}`. Giữ GUID trong `test_id`, loại phép kiểm, trạng thái, thời điểm chạy cuối và dung sai gốc. Nếu nhiều test trùng tên, hỏi một câu phân biệt theo phạm vi, hai bộ môn hoặc GUID. Không chọn test đầu tiên theo thứ tự.
- Dùng `{"action":"results","test_id":"12345678-1234-1234-1234-123456789abc","limit":20}`, thay GUID minh họa bằng mã vừa xác minh. Ghi nguồn là **kết quả đã lưu**. Số mục cấp đầu `top_level_items` có thể bao gồm nhóm. Sau dòng tóm tắt, từng dòng là một kết quả riêng lẻ, kể cả trong nhóm. Tránh đếm hai lần.
- `models`, `selection` và `tests` có giới hạn 200 mục. `results` nhận từ 1 đến 199. Nếu có `truncated`, nêu rõ phạm vi chưa đọc. Phân trang chỉ trả phần đã thu. Giữ nguyên `distance_raw` và `tolerance_raw` cho đến khi xác minh đơn vị trong ứng dụng.
- Chọn một vấn đề điển hình, ghi người cần kiểm và đề nghị kiểm lại. Kết quả cũ, dở dang, nguồn thiếu hoặc bảng trống không đủ căn cứ kết luận hết va chạm. Không tự đóng issue BCF hoặc đưa dữ liệu lên CDE.

## Đối chiếu trước khi lập nháp

Với đủ ba báo cáo models, tests, results và bảng kiểm Clash Detective độc lập, dùng `navis_reconcile_saved` nếu có. Giữ đúng mã nguồn, lần sửa, GUID phép kiểm và thời điểm chạy. Xác minh đơn vị và dấu khoảng cách riêng. Rà từng sai lệch và chuyển cho người kiểm khi `reviewable` là false, kể cả khi hai nguồn khớp. Bản trích đã lưu luôn thiếu bằng chứng về phạm vi hiện tại. Không tự đóng vấn đề. Bộ thử 0.14.0 chỉ dùng dữ liệu mô phỏng.

## Chỉ lập kế hoạch chạy lại khi được yêu cầu

Ở `read_only` dừng tại phiếu bàn giao. Để đề xuất chạy lại cần `plan_and_approve`, bản sao NWF, đúng một GUID phép kiểm, hai tập chọn có phần tử và người phụ trách xác nhận liên kết, tọa độ, dung sai cùng quy tắc bỏ qua. Việc chạy lại thay đổi trạng thái phối hợp.

Dùng `navis_propose_test` với `document_id`, `revision` và `test_id`. Nếu phiên cung cấp công cụ tổng quát, có thể thay bằng `native_propose` với hai mã phiên và `change` gồm `action` là `rerun` cùng `test_id`. Chỉ dùng một cách. Mở báo cáo xem trước, so số phần tử hai phía với phạm vi đã thống nhất. Nếu đúng, gọi `plan_actions` với `target_id` bằng `document_id`, đúng `revision` và `proposal_ids` chỉ gồm mã đề xuất này. Dừng để người có trách nhiệm duyệt và xác nhận trực tiếp trong Manage.

Khi rà sau thao tác, gọi lại `native_status` rồi đọc `tests` và `results` cho cùng GUID. So thời gian chạy, trạng thái và chênh lệch với mốc cũ. Nếu hết thời gian, mất phản hồi hoặc có `CHECK_RERUN_OUTCOME`, ghi “chờ đối soát” và kiểm trực tiếp Clash Detective. Không tự lặp lệnh, lưu tệp hay chuyển sang động cơ kiểm IFC.

**Mẫu bàn giao** — Khu vực · mô hình nguồn và lần sửa · GUID test · lần chạy · trạng thái · GUID kết quả · khoảng cách và đơn vị · giới hạn dữ liệu · người xử lý · mốc kiểm lại.
