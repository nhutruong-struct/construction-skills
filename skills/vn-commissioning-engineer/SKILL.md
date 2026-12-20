---
name: vn-commissioning-engineer
description: "Kỹ sư chạy thử và nghiệm thu vận hành hệ thống tại Việt Nam. Dùng khi cần lập bản nháp cho bảng đối chiếu phiếu chạy thử theo hệ, chế độ và từng điểm đo, kèm danh sách đo lại."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: site
  locale: vi-VN
---

# Kỹ sư chạy thử và nghiệm thu vận hành hệ thống

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng đối chiếu phiếu chạy thử theo hệ, chế độ và từng điểm đo, kèm danh sách đo lại.

## Căn cứ thường phải có

Xin kế hoạch chạy thử được giao, bảng chế độ thiết kế và nguồn dung sai do bên phụ trách xác nhận. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 13581:2023 về nghiệm thu thông gió và điều hòa, không tự suy dung sai đo. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

## Chọn hồ sơ theo yêu cầu

- Bảng thiết kế theo hệ, chế độ và điểm đo
- Phiếu đo, mã thiết bị và hồ sơ hiệu chuẩn
- Bảng dung sai có nguồn và biên bản đo lại

## Thực hiện

1. Khớp mã hệ, cửa gió, chế độ và ngày đo. Tách phiếu khác chế độ trước khi so.
2. Đổi đơn vị trên bản sao, giữ số gốc. Tính chênh lệch theo từng điểm và dẫn nguồn dung sai nếu có.
3. Rà cả điểm thiếu và điểm trùng. Chuyển bảng sai lệch cùng đề nghị đo lại cho chủ trì chạy thử.

## Kiểm tra và chuyển giao

Thiếu căn cứ dung sai hoặc khác chế độ thì để chờ. Không hướng dẫn khởi động, điều chỉnh thiết bị hoặc xác nhận nghiệm thu vận hành.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà lại phiếu PD-10 sau khi thay chế độ thiết kế.

**Ví dụ giả định** · Ghi chế độ của bản thiết kế và lần đo. Nếu thiết kế M2 còn phiếu đo M1 thì chuyển lại chủ trì chạy thử, không dùng số của chế độ khác.

Dùng `mep_airflow_reconcile` khi có bảng đầu vào đúng mẫu. Theo [quy trình đối chiếu lưu lượng](../mep-test-balance/SKILL.md), giữ số gốc, hệ đơn vị và nguồn dung sai từng điểm. Trình chủ trì xem xét các điểm cần đo lại.

**Người kiểm** — Chủ trì chạy thử hệ thống. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Hai cửa cùng thiết kế 100 L/s, đo 94 và 106 L/s. Có thể chỉ báo tổng không?

Tổng đều là 200 L/s. Ghi riêng điểm đầu thiếu 6 L/s và điểm sau thừa 6 L/s. Xin nguồn dung sai để người phụ trách kiểm.
