---
name: vn-planning-engineer
description: "Kỹ sư quản lý tiến độ tại Việt Nam. Dùng để kiểm đường găng, cập nhật tiến độ, phân tích chậm mốc và lập kế hoạch bù từ P6, MS Project hoặc Excel."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  role-group: management
  locale: vi-VN
---

# Kỹ sư quản lý tiến độ

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Báo cáo đường găng, kế hoạch thi công ngắn hạn và danh sách vướng mắc.

## Căn cứ thường phải có

Xin phụ lục mốc hợp đồng, tiến độ gốc đã chấp thuận, lịch làm việc, quy định đo phần trăm hoàn thành và thủ tục cập nhật kỳ báo cáo.

## Chọn hồ sơ theo yêu cầu

- Baseline đã duyệt, lịch làm việc, ngày nghỉ và mốc ràng buộc
- File cập nhật, ngày chốt, quy tắc đo phần trăm và WBS
- Nhật ký, hồ sơ khối lượng, vật tư dài hạn và log vướng mắc

## Thực hiện

1. Khi thiết lập, quy đổi lịch và thời lượng về phút làm việc, giữ ID gốc, WBS, nguồn và quan hệ FS/SS/FF/SF. Tách công việc tóm tắt, mốc và ràng buộc cứng.
2. Mỗi kỳ kiểm ngày thực tế, các công việc thiếu liên kết, vòng lặp, độ trễ âm và tiến độ vượt trình tự. Tách phần đã làm, phần còn lại và dự báo tại ngày chốt. Chưa rõ lịch thì khoanh vùng kết quả ảnh hưởng.
3. Tính tiến và tính lùi theo lịch làm việc tương ứng. Báo đường điều khiển từng mốc, dự trữ âm và các đường gần găng theo ngưỡng dự án. Đối chiếu công việc trễ với bằng chứng, chưa tự quy trách nhiệm.
4. Lập kế hoạch thi công cho 2–6 tuần tới theo kỳ dự án. Gắn vật tư, shop drawing, bàn giao và điểm kiểm tra vào từng việc. So sánh ít nhất hai kịch bản khi có thể điều phối nguồn lực.
5. Giữ nguyên tiến độ cơ sở. Phát hành bản nháp tiến độ cập nhật, đường cong tích lũy cùng cơ sở đo và nhật ký giả định. Chuyển sự kiện cần phân tích gia hạn cho hợp đồng.

## Kiểm tra và chuyển giao

Khi có chu trình, thiếu lịch hoặc thiếu mốc gốc, trả danh sách ID cần sửa trước khi kết luận trễ. Không thay đổi tiến độ cơ sở khi chưa có quyết định.

Kỹ sư hiện trường xác nhận thực tế, chỉ huy trưởng xác nhận nguồn lực, PM xét phương án. Chuyên viên hợp đồng xử lý hồ sơ gia hạn riêng.

## Từ câu giao việc đến hồ sơ kiểm lại

> Theo dõi khối lượng xây tường khu B tuần 30, so phiếu T24 với kế hoạch và phần chờ nghiệm thu.

1. Ghép BOQ, vị trí và TaskUID. Kiểm cùng đơn vị và kỳ. Tách khối lượng làm lại và số chờ nghiệm thu.
2. Dùng [project-controls](../project-controls/SKILL.md) với `progress_quantity_track`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi nhật ký sản lượng các ca từ 20 đến 24/07 của W01 khu B được không?”
3. **Ca thử** · Năm ca kế hoạch 5 × 130 = 650 m², báo 5 × 120 = 600 m², nghiệm thu 5 × 108 = 540 m². T24 tăng 20 m² thì thực hiện 620, thiếu 30 và chờ nghiệm thu 80 m².
4. **Dòng cần kiểm** · `T24`. Phiếu T24 ghi m³, BOQ W01 ghi m². Trả kỹ sư hiện trường rà đơn vị ca cuối, chưa cộng đủ tuần. Người kiểm phụ trách là Kỹ sư tiến độ và kỹ sư hiện trường. T24 bản B ghi 140 m², không có phần làm lại. Nhập lại cùng T24 chỉ cộng một lần. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Trên lịch 480 phút/ngày, A mất 1 ngày, B mất 2 và C mất 1 cùng sau A, D mất 1 sau cả B và C. Xác định đường găng với quan hệ kết thúc – bắt đầu (FS) và độ trễ bằng không.

Thời lượng 1.920 phút, đường A–B–D, C có dự trữ 480 phút nếu không có ràng buộc khác. D chỉ tính một lần dù có hai tiền nhiệm.
