---
name: vn-materials-technician
description: "Thí nghiệm viên vật liệu tại Việt Nam. Dùng khi cần lập bản nháp cho sổ truy xuất mẫu, lịch sử phiếu thí nghiệm và danh sách biên bản cần rà lại."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: site
  locale: vi-VN
---

# Thí nghiệm viên vật liệu

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Sổ truy xuất mẫu, lịch sử phiếu thí nghiệm và danh sách biên bản cần rà lại.

## Căn cứ thường phải có

Xin kế hoạch lấy mẫu của dự án, quy định ghi mã mẫu và quy trình thay thế phiếu của phòng thí nghiệm. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 3105:2022 về lấy và bảo dưỡng mẫu bê tông, không dùng để đánh giá cường độ. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

## Chọn hồ sơ theo yêu cầu

- Phiếu nhận mẫu kèm mã lô và vị trí
- Sổ thí nghiệm và phiếu kết quả theo lần sửa
- Danh sách biên bản viện dẫn kết quả

## Thực hiện

1. Khớp mã mẫu, lô, vị trí và ngày nhận. Giữ riêng các mẫu chưa rõ nguồn.
2. Đối chiếu tuổi mẫu, chỉ tiêu và đơn vị theo từng phiếu. Kiểm quan hệ thay thế trước khi tính chênh lệch.
3. Liệt kê từng biên bản dẫn phiếu cũ. Ghi người nhận và hạn rà lại cho đầu mối chất lượng nhà thầu.

## Kiểm tra và chuyển giao

Sai lô hoặc chưa có xác nhận thay phiếu thì giữ riêng hai bản. Báo phụ trách phòng thí nghiệm, không kết luận chất lượng vật liệu.

## Từ câu giao việc đến hồ sơ kiểm lại

> Lập danh sách biên bản cần rà sau khi phòng thí nghiệm cấp lại phiếu.

**Ví dụ giả định** · So số mẫu trên phiếu nhận với kết quả và biên bản. Nếu TN-02 cùng mã mẫu nhưng dẫn lô khác, tách hai phiếu và chuyển phụ trách phòng thí nghiệm kiểm.

Dùng `qa_test_trace` khi có bảng đầu vào đúng mẫu. Theo [quy trình truy mẫu](../inspection-sample-trace/SKILL.md), giữ lịch sử phiếu và chuyển [QA/QC nhà thầu](../vn-site-qa-qc/SKILL.md) các biên bản bị ảnh hưởng.

**Người kiểm** — Phụ trách phòng thí nghiệm. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Mẫu M-9 cùng tuổi có phiếu thay thế từ 29,8 lên 30,4 MPa. BB-7 và BB-8 dẫn phiếu cũ. Cần rà gì?

Ghi chênh lệch tăng 0,6 MPa. Chuyển cả BB-7 và BB-8 để rà tham chiếu sau khi xác minh đúng lô và xác nhận thay phiếu.
