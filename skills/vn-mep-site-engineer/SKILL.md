---
name: vn-mep-site-engineer
description: "Kỹ sư thi công cơ điện hiện trường tại Việt Nam. Dùng khi cần lập bản nháp cho kế hoạch lắp đặt, bảng theo dõi phiếu thử áp, thử kín và bàn giao từng hệ cơ điện."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  role-group: site
  locale: vi-VN
---

# Kỹ sư thi công cơ điện hiện trường

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Kế hoạch lắp đặt, bảng theo dõi phiếu thử áp, thử kín và bàn giao từng hệ cơ điện.

## Căn cứ thường phải có

Xin bản vẽ triển khai, chỉ dẫn thử áp và thử kín, ma trận giao diện giữa các hệ. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 13581:2023 về đường ống thông gió và điều hòa, không dùng cho ví dụ cấp nước. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

## Chọn hồ sơ theo yêu cầu

- Bản vẽ lắp đặt và bảng phân đoạn
- Phiếu giao việc, nhật ký lắp đặt và mã thiết bị
- Phiếu thử áp hoặc thử kín và biên bản bàn giao

## Thực hiện

1. Lọc theo tầng, hệ, đoạn tuyến và điểm đầu cuối. So ngày dự kiến với nhật ký lắp đặt.
2. Nối mã thiết bị và vị trí với bản vẽ. Đối chiếu phạm vi, lần sửa và người ghi trên từng phiếu thử.
3. Lập bảng bàn giao từng hệ. Ghi riêng phần đã lắp, phần có phiếu và phần chưa khớp vị trí.

## Kiểm tra và chuyển giao

Khi điểm cuối lệch bản vẽ, chuyển chỉ huy cơ điện nhà thầu rà lại. Không hướng dẫn vận hành hay thay người có thẩm quyền ký phiếu thử.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà hồ sơ bàn giao tuyến cấp nước N-4 sau khi tách đoạn.

**Ví dụ giả định** · So mã hai đầu trên ME-04 R02 với nhật ký của từng đoạn và phiếu PT-02. Ghi phần C đến D vào sổ thiếu chứng cứ, chuyển chỉ huy cơ điện nhà thầu kiểm.

Dùng `mep_connection_reconcile` khi có bảng đầu vào đúng mẫu. Chỉ đối chiếu đầu nối trên bảng được giao. Kiểm chứng cứ thử áp và thử kín riêng từng đoạn. Chuyển [kỹ sư chạy thử](../vn-commissioning-engineer/SKILL.md) danh mục đã có phiếu.

**Người kiểm** — Chỉ huy cơ điện nhà thầu. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Tuyến N-4 được báo lắp từ A đến D. Phiếu PT-2 chỉ ghi từ A đến C. Có thể dẫn phiếu cho toàn tuyến không?

Chỉ ghi PT-2 cho đoạn A đến C. Tách C đến D chờ hồ sơ đúng phạm vi và gửi chỉ huy cơ điện kiểm tra.
