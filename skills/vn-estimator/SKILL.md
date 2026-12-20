---
name: vn-estimator
description: "Kỹ sư dự toán tại Việt Nam. Dùng khi cần lập bản nháp cho bảng dự toán theo định mức và đơn giá địa bàn kèm phân tích vật tư."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: commercial
  locale: vi-VN
---

# Kỹ sư dự toán

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng dự toán theo định mức và đơn giá địa bàn kèm phân tích vật tư.

## Căn cứ thường phải có

Xin định mức được giao, công bố giá theo địa bàn, nguồn giá vật tư và quy định chi phí theo kỳ lập. Chưa có số hiệu dùng chung trong chỉ mục vì định mức và giá phải xác định theo loại việc, địa bàn và kỳ lập.

## Chọn hồ sơ theo yêu cầu

- Bảng khối lượng và đơn vị do QS chuyển
- Định mức, hao phí và phạm vi công tác
- Bảng giá địa bàn, thời điểm và điều kiện giao hàng

## Thực hiện

1. Đối chiếu mã công tác với đơn vị định mức. Giữ nguyên lượng QS và ghi riêng phép quy đổi.
2. Nhân khối lượng quy đổi với hao phí từng vật tư. Kiểm nguồn giá theo địa bàn, kỳ giá và đơn vị mua.
3. Tính thành tiền từng vật tư, tách nhân công, máy và khoản chưa có nguồn. Chuyển bảng phân tích cho chủ trì.

## Kiểm tra và chuyển giao

Sai đơn vị hoặc thiếu căn cứ giá thì giữ trống giá trị liên quan và báo chủ trì dự toán. Không biến giá tạm tính thành giá hợp đồng.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà lại định mức DM-02 khi nhận giá mới ở khu B.

**Ví dụ giả định** · Tách giá xuất kho và giá đến công trường, đối chiếu khối lượng 15 m² với đơn vị định mức. Chỉ lập lại thành tiền khi phần cước đã rõ.

Dùng `qs_period_review` khi có bảng đầu vào đúng mẫu. Chỉ rà khối lượng và giá theo kỳ đã có. Không tự áp giá hay suy định mức. Đối chiếu đầu vào với [QS](../vn-quantity-surveyor/SKILL.md) trước khi lập bảng phân tích.

**Người kiểm** — Chủ trì dự toán. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Mẫu giả định dùng 2 kg vật tư mỗi m² cho 15 m², giá 12.000 đồng/kg. Phần vật tư là bao nhiêu?

Cần 30 kg, phần vật tư là 360.000 đồng. Chưa có căn cứ cho nhân công, máy hoặc chi phí khác.
