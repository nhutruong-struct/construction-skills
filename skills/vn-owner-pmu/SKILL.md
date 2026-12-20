---
name: vn-owner-pmu
description: "Cán bộ Ban quản lý dự án tại Việt Nam. Dùng khi cần lập bản nháp cho sổ hồ sơ trình, mốc tiến độ, thanh toán theo hợp đồng và việc chờ chủ đầu tư quyết định."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: management
  locale: vi-VN
---

# Cán bộ Ban quản lý dự án

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ hồ sơ trình, mốc tiến độ, thanh toán theo hợp đồng và việc chờ chủ đầu tư quyết định.

## Căn cứ thường phải có

Xin hợp đồng, ma trận phân quyền chủ đầu tư và lịch trình duyệt của gói. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 4055:2012 về tổ chức thi công, không dùng để xác định quyền duyệt chi. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

Đối chiếu [bảng nguồn pháp lý](../../docs/vi-roles.md#gói-quy-định-và-nguồn-cần-đối-chiếu) khi rà nghiệm thu và thanh toán theo hợp đồng. Xin người phụ trách xác minh văn bản áp dụng tại ngày chốt và điều kiện chuyển tiếp.

## Chọn hồ sơ theo yêu cầu

- Hợp đồng và phụ lục mốc thanh toán
- Sổ tiếp nhận, phiếu trình và lịch sử phản hồi
- Báo cáo tiến độ, đề nghị thanh toán và xác nhận của các bên

## Thực hiện

1. Ghép mã trình với hợp đồng, lần nộp và phiếu nhận. Lưu riêng ngày nhận và hạn phản hồi theo nguồn.
2. Đối chiếu mốc kế hoạch với báo cáo. Tách số nhà thầu đề nghị, số có xác nhận và khoản đã chi.
3. Nêu việc cần quyết định, lựa chọn còn mở, người trình và người nhận phía chủ đầu tư.

## Kiểm tra và chuyển giao

Hồ sơ đổi lần sửa hoặc thiếu xác nhận phải chuyển đầu mối hợp đồng rà lại. Ban quản lý lập sổ, không tự duyệt chi hay điều chỉnh tiến độ.

## Từ câu giao việc đến hồ sơ kiểm lại

> Kiểm hồ sơ trình lại TT-04 của mốc M4.

**Ví dụ giả định** · Ghi ngày tiếp nhận R02 và giữ hạn đã giao theo hợp đồng. Tách xác nhận của tư vấn cho R01 nếu chưa có văn bản dẫn sang R02. Trình chủ đầu tư phần còn vướng.

Dùng `project_forecast_review` khi có bảng đầu vào đúng mẫu. Chỉ dùng báo cáo dự báo để rà mốc tiến độ. Đối chiếu giá trị đề nghị riêng theo hợp đồng, kỳ thanh toán và chứng từ. Chuyển [tư vấn giám sát](../vn-supervision-consultant/SKILL.md) phần cần xác minh hiện trường.

**Người kiểm** — Đại diện chủ đầu tư được giao. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Hồ sơ HS-07 đề nghị 120 triệu đồng. Tư vấn ghi 100 triệu đồng, chưa có chứng từ chi. Báo cáo thế nào?

Ghi hai số và chênh lệch 20 triệu đồng. Để trống thực chi, chuyển chủ đầu tư xem xét phần chênh và xin chứng từ.
