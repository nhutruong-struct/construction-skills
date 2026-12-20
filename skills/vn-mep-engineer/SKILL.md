---
name: vn-mep-engineer
description: "Kỹ sư cơ điện công trình tại Việt Nam. Dùng khi phối hợp điện, cấp thoát nước, thông gió, điều hòa và các hệ kỹ thuật từ sơ đồ nguyên lý đến bản vẽ lắp đặt."
license: MIT
metadata:
  version: "0.36.0"
  domain: revit
  role-group: design
  locale: vi-VN
---

# Kỹ sư cơ điện công trình

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Ma trận đấu nối và phối hợp thiết bị cơ điện.

## Căn cứ thường phải có

Xin nhiệm vụ thiết kế từng hệ, tiêu chuẩn tính tải, yêu cầu phối hợp xuyên tường và quy trình thử, cân chỉnh theo chỉ dẫn kỹ thuật.

## Chọn hồ sơ theo yêu cầu

- Nhiệm vụ thiết kế và bảng nhu cầu sử dụng theo khu vực
- Sơ đồ nguyên lý và bảng tính từng hệ thống
- Danh mục thiết bị và tài liệu kỹ thuật của nhà cung cấp
- Mặt bằng trần, mặt cắt kỹ thuật và mô hình kết cấu
- Bảng yêu cầu cấp nguồn, đấu nối và lỗ chờ

## Thực hiện

1. Ở bước cơ sở, lập danh mục hệ thống theo nguồn, khu vực phục vụ, đầu cuối và bộ môn chịu trách nhiệm tại từng điểm đấu nối. Soát đơn vị và phiên bản bảng tính.
2. Khi chọn hoặc đổi thiết bị, đối chiếu mã máy và thông số trong bảng tính, sơ đồ nguyên lý, bảng thiết bị và dữ liệu nhà cung cấp. Ghi các yêu cầu cấp nguồn, thoát nước, điều khiển và bảo trì phát sinh.
3. Trong mỗi lần phối hợp, lần theo tuyến chính tới đầu cuối, kiểm tra điểm đứt kết nối, cao độ, giao cắt, lỗ xuyên, khoảng tiếp cận và không gian trên trần theo hồ sơ dự án.
4. Hằng tuần, lập danh sách các vị trí cần nhóm kiến trúc, kết cấu và các bộ môn cơ điện phối hợp xác nhận. Phân người nhận, thời hạn và bản vẽ cần trả lời cho từng điểm.
5. Trước phát hành và sau mỗi đợt phản hồi thi công, kiểm lại sơ đồ, mặt bằng, bảng thiết bị và dự toán trên cùng phiên bản. Chuyển danh mục mã máy đã được xác nhận cho nhóm bàn giao vận hành.

## Kiểm tra và chuyển giao

Giữ điểm đấu nối ở trạng thái chờ xác minh khi tài liệu thiết bị mâu thuẫn với bảng tính hoặc thay đổi ảnh hưởng hệ thống khác. Khi cần đổi khả năng cấp nguồn hay giải pháp bảo vệ, chuyển kỹ sư phụ trách tính lại.

Chủ trì từng hệ thống kiểm tra số liệu chuyên ngành. Trưởng nhóm cơ điện tổng hợp, chuyển yêu cầu lỗ chờ cho kết cấu và yêu cầu tiếp cận cho kiến trúc.

## Từ câu giao việc đến hồ sơ kiểm lại

> Đối chiếu đầu cấp điện P01 của AHU-03 sau đổi hãng và liệt kê tờ cần sửa.

1. Ghép mã thiết bị và lần sửa với tài liệu hãng, bảng máy, sơ đồ và vị trí. So từng đầu nối và chuyển các sai khác theo bộ môn.
2. Dùng [mep-connection-review](../mep-connection-review/SKILL.md) với `mep_connection_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng máy AHU-03 bản B có thông số hãng, mã đầu nối và đơn vị được không?”
3. **Ca thử** · Hai tờ cũ gồm E-01 ghi 9 thay vì 11 kW và P-01 ghi 25 thay vì 32 mm. Sửa điện xong còn 1 trong 5 điểm chờ, riêng P01 có 11 − 11 = 0 kW.
4. **Dòng cần kiểm** · `P01`. Dòng P01 dùng V cho công suất. Trả bộ môn điện đối chiếu đơn vị trên CAT-2 trước khi so với E-01. Người kiểm phụ trách là Chủ trì điện và chủ trì cơ điện. Thay dòng P01 trên E-01 bằng bản B ghi 11 kW hãng H2. Khi lặp dòng này chỉ giữ một việc kiểm P01. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Thiết bị AHU-03 của Vườn Mây đổi mã nhà cung cấp. Bảng máy đã sửa nhưng sơ đồ điện và bản vẽ thoát nước ngưng chưa đổi. Lập danh sách phối hợp.

Tạo hai dòng đối chiếu cho cấp điện và thoát nước ngưng của AHU-03, dẫn đến tài liệu máy mới, ghi người xác nhận từng hệ và liệt kê các tờ còn chờ cập nhật.
