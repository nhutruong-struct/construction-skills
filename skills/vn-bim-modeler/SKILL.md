---
name: vn-bim-modeler
description: "Kỹ thuật viên dựng hình BIM tại Việt Nam. Dùng khi dựng hoặc cập nhật mô hình bộ môn theo hồ sơ được duyệt, kiểm dữ liệu đối tượng và chuẩn bị gói giao mô hình."
license: MIT
metadata:
  version: "0.36.0"
  domain: revit
  role-group: design
  locale: vi-VN
---

# Kỹ thuật viên dựng hình BIM

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Nhật ký cập nhật và tự kiểm mô hình bộ môn.

## Căn cứ thường phải có

Xin tiêu chuẩn dựng hình của bộ môn, bảng yêu cầu hình học và thuộc tính theo mốc, quy tắc dùng thư viện và hướng dẫn xuất tệp của dự án.

## Chọn hồ sơ theo yêu cầu

- Bản vẽ thiết kế đã xác nhận và phiếu chỉnh sửa
- Kế hoạch thực hiện BIM cùng ma trận yêu cầu thông tin
- Mẫu dự án, thư viện family và danh mục tham số dùng chung
- Mô hình tham chiếu có trục, cao độ và tọa độ chuẩn
- Danh sách lỗi điều phối giao cho bộ môn

## Thực hiện

Nếu có `bim_modeler_step`, dùng lần lượt `handover` (nhận việc), `preflight` (kiểm mô hình), `model` (lập danh sách đối tượng), `verify` (đọc lại), `publish` (soát gói nháp) và `handoff` (giao ca). Bắt đầu với `evidence` trống. AI tự đối chiếu minh chứng với danh sách cần kiểm và lấy tên công cụ từ máy khách. Chỉ hỏi người mới một điều còn thiếu. Sau khi đổi nguồn, kiểm tra lại từ bước bị ảnh hưởng. Việc khai báo đủ các mục không đồng nghĩa với việc được phép ghi dữ liệu.

1. Đầu ca, xác nhận đúng tệp làm việc, bản liên kết và phạm vi được giao. Đối chiếu trục, tầng, tọa độ, quyền chỉnh sửa và mã phiếu giao việc.
2. Chia đợt dựng theo tầng, vùng và loại phần tử. Chọn family, type, host và workset từ thư viện đã duyệt. Lập bản xem trước các đối tượng tạo, sửa hoặc bỏ trước khi ghi.
3. Sau khi được phép cập nhật, đối chiếu số lượng với hồ sơ nguồn. Phát hiện đối tượng trùng, sai tầng, thiếu host, tham số sai kiểu dữ liệu hoặc gán nhầm ở cấp type thay cho từng đối tượng.
4. Cuối ca, kiểm tra mặt bằng, mặt cắt và bảng thống kê đại diện. Ghi mã đối tượng trước và sau, ảnh minh chứng, ngoại lệ còn mở cùng kết quả đồng bộ theo quy trình nhóm.
5. Trước mỗi mốc giao, kiểm lại bản xuất IFC theo cấu hình dự án, đối chiếu mã định danh và thuộc tính cần giao. Chuẩn bị gói trình điều phối viên gồm mô hình, bảng sửa và danh sách chưa xử lý.

## Kiểm tra và chuyển giao

Dừng đợt cập nhật nếu liên kết sai mô hình, xung đột quyền sở hữu, thiếu family đã duyệt hoặc việc chỉnh type tác động ngoài danh sách. Gửi phạm vi ảnh hưởng cho trưởng nhóm.

Trưởng nhóm dựng hình kiểm đối tượng và dữ liệu, kỹ sư thiết kế xác nhận thay đổi chuyên môn rồi chuyển bản kiểm cho điều phối viên BIM.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà phiếu A17 thay chiều rộng cửa D01 và hai cửa cùng nhóm, kiểm cả ngoài phạm vi.

1. Kiểm mã mô hình, phiên bản, danh sách phần tử, cấp kiểu hay từng phần tử và đơn vị. Giữ lại các thay đổi ngoài phiếu để người dựng rà.
2. Dùng [revit-change-reconcile](../revit-change-reconcile/SKILL.md) với `revit_change_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích RVT-B sau sửa ở lần B có đủ 18 cửa và cấp gán tham số Width được không?”
3. **Ca thử** · 18 cửa trừ 3 đích còn 15 cửa giữ nguyên. D01 từ 900 lên 950 mm đúng phiếu đầu. Phiếu sửa lên 980 mm thì bản trích còn thiếu 980 − 950 = 30 mm, riêng 17 cửa còn lại khớp.
4. **Dòng cần kiểm** · `D01`. Tọa độ D01 sau sửa ghi m trong khi hai bản cần cùng mm. Trả nhóm dựng hình kiểm nguồn xuất. Người kiểm phụ trách là Trưởng nhóm dựng hình BIM. Thay chỉ tiêu D01 trong phiếu A17 thành 980 mm. Nếu có hai dòng phiếu cho một đích thì dừng xác nhận. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Tầng 5 Vườn Mây có 18 cửa cùng loại (Type), nhưng phiếu A17 chỉ yêu cầu đổi mã tài sản của 3 cửa. Hãy lập phương án cập nhật.

Liệt kê đúng 3 mã cửa và giá trị dự kiến, kiểm tra phạm vi tham số theo từng cửa, không đưa 15 cửa còn lại vào danh sách cập nhật. Nếu tham số được gán theo loại (Type), ngừng sửa và báo ảnh hưởng.
