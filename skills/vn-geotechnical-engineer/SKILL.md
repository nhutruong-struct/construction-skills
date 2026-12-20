---
name: vn-geotechnical-engineer
description: "Kỹ sư địa kỹ thuật và địa chất công trình tại Việt Nam. Dùng khi tổng hợp khảo sát địa chất, đối chiếu kết quả thí nghiệm và chuẩn bị hồ sơ đầu vào địa kỹ thuật phục vụ thiết kế."
license: MIT
metadata:
  version: "0.36.0"
  domain: design
  role-group: design
  locale: vi-VN
---

# Kỹ sư địa kỹ thuật và địa chất công trình

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng truy xuất mẫu và kiểm tra đầu vào địa kỹ thuật.

## Căn cứ thường phải có

Xin nhiệm vụ khảo sát, phương án khoan và lấy mẫu, tiêu chuẩn thí nghiệm và quy định ghi mực nước theo thời điểm quan trắc.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ khảo sát địa chất và sơ đồ vị trí hố khoan
- Nhật ký khoan, cột địa tầng và phiếu lấy mẫu
- Biên bản thí nghiệm hiện trường và phiếu kết quả phòng thí nghiệm
- Bảng quan trắc mực nước dưới đất theo thời điểm
- Mặt bằng công trình dự kiến và yêu cầu đầu vào của nhóm kết cấu

## Thực hiện

1. Đầu đợt khảo sát, đối chiếu vị trí và cao độ miệng hố khoan với nền trắc địa, ranh công trình và nhiệm vụ khảo sát. Đánh dấu vùng thiếu dữ liệu trực tiếp.
2. Mỗi ngày nhận nhật ký, nối mã hố khoan, khoảng sâu, mã mẫu và phiếu thí nghiệm. Phát hiện khoảng sâu chồng lấn, mẫu mất liên kết và thay đổi phương pháp thử.
3. Khi có kết quả phòng thí nghiệm, chuẩn hóa tên chỉ tiêu và đơn vị, giữ giá trị gốc, điều kiện thử và nguồn. Đưa các điểm bất thường vào danh sách cần xác minh với phòng thí nghiệm.
4. Tổng hợp mặt cắt địa chất và bảng phân lớp đất theo tài liệu chuyên môn đã xác nhận. Tách quan sát trực tiếp khỏi vùng nội suy, kèm thời điểm quan trắc nước và giới hạn sử dụng của từng tập số liệu.
5. Trước mỗi mốc thiết kế, đối chiếu nhu cầu thông số của nhóm thiết kế móng với dữ liệu có căn cứ. Trình chủ trì địa kỹ thuật các chỉ tiêu còn thiếu và đề xuất phạm vi khảo sát bổ sung để xem xét.

## Kiểm tra và chuyển giao

Cô lập số liệu không rõ mẫu, độ sâu hoặc đơn vị. Nếu mâu thuẫn làm thay đổi phân lớp hay giả thiết nền móng, chuyển chủ trì địa kỹ thuật xem xét trước khi dùng để tính.

Đơn vị thí nghiệm xác nhận phiếu gốc, chủ trì địa kỹ thuật duyệt phân lớp và thông số sử dụng, sau đó bàn giao cho chủ trì thiết kế nền móng.

## Từ câu giao việc đến hồ sơ kiểm lại

> Truy mẫu M02 từ hố khoan đến phiếu thay thế và tìm bảng chỉ tiêu phải sửa.

1. Ghép hố khoan, khoảng sâu, mẫu, phiếu giao nhận và lần phát hành kết quả. Cô lập mã trùng trước khi dùng cho mặt cắt hay bảng chỉ tiêu.
2. Dùng [geotech-sample-trace](../geotech-sample-trace/SKILL.md) với `geo_sample_trace`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích phiếu thí nghiệm có cả TN2 và TN2B cùng đơn vị và phương pháp được không?”
3. **Ca thử** · M02 tại HK-01 sâu 2–3 m có w tăng 19,5 − 18 = 1,5 điểm phần trăm. Cập nhật B01 và B03 thì 4 bảng chờ giảm còn 2 do M07 vẫn trùng ở HK-02 và HK-03.
4. **Dòng cần kiểm** · `M02`. TN2B của M02 ghi kPa trong khi TN2 dùng %. Trả phòng thí nghiệm xác nhận đơn vị chỉ tiêu w. Người kiểm phụ trách là Phòng thí nghiệm và chủ trì địa kỹ thuật. B01 và B03 đổi sang TN2B với 19,5 %. Nếu TN2B lặp thì chưa xác định được phiếu hiện hành. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Tại Vườn Mây, phiếu thí nghiệm ghi mẫu M07 thuộc HK-02 nhưng nhật ký lấy mẫu lại ghi HK-03. Hãy rà các bảng đang dùng M07.

Ghi cả hai nguồn của M07, truy danh mục bảng và lớp đất có liên quan, tạm loại mẫu khỏi tập thông số được xác nhận và lập yêu cầu đối soát với đơn vị thí nghiệm.
