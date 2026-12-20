---
name: vn-closeout-engineer
description: "Kỹ sư hồ sơ hoàn công và thanh quyết toán tại Việt Nam. Dùng khi cần lập bản nháp cho danh mục hoàn công, sổ phát hành và thu hồi bản vẽ, bảng nối hồ sơ quyết toán."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: support
  locale: vi-VN
---

# Kỹ sư hồ sơ hoàn công và thanh quyết toán

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Danh mục hoàn công, sổ phát hành và thu hồi bản vẽ, bảng nối hồ sơ quyết toán.

## Căn cứ thường phải có

Xin danh mục hoàn công theo hợp đồng, quy định kiểm soát tài liệu và hồ sơ quyết toán được giao. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 4055:2012 về tổ chức thi công, không dùng để quyết toán. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

Đối chiếu [bảng nguồn pháp lý](../../docs/vi-roles.md#gói-quy-định-và-nguồn-cần-đối-chiếu) khi rà hồ sơ hoàn thành công trình và thanh quyết toán. Xin người phụ trách xác minh văn bản áp dụng tại ngày chốt và điều kiện chuyển tiếp.

## Chọn hồ sơ theo yêu cầu

- Danh mục hồ sơ hoàn công theo hạng mục
- Bản vẽ, phiếu phát hành và xác nhận thu hồi
- Biên bản nghiệm thu và bảng khối lượng quyết toán

## Thực hiện

1. Lập một dòng theo hạng mục, số bản vẽ, lần sửa và nơi nhận. Gắn mã phiếu từng lần phát hành.
2. Nối bản thay thế với bản bị thu hồi, kiểm biên nhận từng nơi. Giữ lịch sử của cả hai bản.
3. Ghép biên bản với mã khối lượng của QS. Tách dòng chưa có nguồn hoàn công cho bộ phận hợp đồng.

## Kiểm tra và chuyển giao

Thiếu xác nhận thu hồi hoặc lệch lần sửa thì giữ mục mở và báo trưởng hồ sơ nhà thầu. Không tự phát hành hoặc xác nhận giá trị quyết toán.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà một dòng quyết toán QT-22 khi thay bản HC-02.

**Ví dụ giả định** · Kiểm PH-09, biên nhận của từng nơi và tham chiếu BB-02. Nếu biên bản dẫn bản cũ, chuyển QS đối chiếu trước khi đưa dòng vào bảng tổng hợp.

Dùng `cde_check_delivery` khi có bảng đầu vào đúng mẫu. Chỉ rà danh sách giao nộp, lần sửa và nơi nhận. Kiểm bằng chứng thu hồi từng nơi trên sổ riêng, không tự đồng bộ tệp.

**Người kiểm** — Trưởng bộ phận hồ sơ nhà thầu. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Nguồn hoàn công phải đối chiếu

- Chốt phạm vi tại [bàn giao vị trí](../vn-role-start/SKILL.md). Lấy nhật ký ở [kỹ sư hiện trường](../vn-site-engineer/SKILL.md) và chứng cứ lắp đặt ở [tổ điện nước](../vn-foreman/references/crews/vn-mep-installer.md).
- Đối chiếu số liệu [trắc đạc](../vn-construction-surveyor/SKILL.md) với [kiểm mốc](../survey-control-review/SKILL.md) trước khi nối bản vẽ.
- Đối chiếu khối lượng [QS](../vn-quantity-surveyor/SKILL.md) và thay đổi [hợp đồng](../vn-contract-claims/SKILL.md). Theo dõi bản bàn giao cho [đơn vị vận hành](../vn-facility-manager/SKILL.md).

## Ca kiểm thử giả định

> Bản HC-02 R03 gửi ba nơi. Hai nơi đã xác nhận thu hồi R02. Còn bao nhiêu việc mở?

Còn một nơi chờ xác nhận. Ghi rõ nơi nhận, số phiếu R03 và bản R02 cần thu hồi. Chưa đóng cả đợt.
