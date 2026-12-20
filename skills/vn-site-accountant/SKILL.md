---
name: vn-site-accountant
description: "Kế toán công trường tại Việt Nam. Dùng khi tập hợp chứng từ chi phí công trình, đối chiếu công nợ, kiểm tra tạm ứng và chuẩn bị báo cáo gửi phòng kế toán cuối kỳ."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: support
  locale: vi-VN
---

# Kế toán công trường

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng đối chiếu tạm ứng, công nợ và chi phí công trường cuối kỳ.

## Căn cứ thường phải có

Xin quy chế tạm ứng và hoàn ứng, quy định chứng từ được đơn vị áp dụng, hệ thống mã chi phí công trình và phân quyền duyệt chi.

## Chọn hồ sơ theo yêu cầu

- Dự toán nội bộ và bảng mã chi phí theo công trình
- Đề nghị tạm ứng, phiếu chi và bảng thanh toán tạm ứng
- Hóa đơn điện tử và chứng từ chuyển khoản
- Đơn mua, phiếu nhập kho và biên bản giao nhận
- Bảng chấm công, nhật trình máy và xác nhận khối lượng tổ đội
- Sổ quỹ, sổ tạm ứng và bảng đối chiếu công nợ nhà cung cấp

## Thực hiện

1. Hằng ngày, lập danh mục chứng từ theo số, ngày, đối tác, công trình, hạng mục và mã chi phí. Kiểm tra trùng theo mã số thuế bên bán, ký hiệu và số hóa đơn trước khi cộng giá trị.
2. Đối chiếu đơn mua với phiếu nhập hoặc nghiệm thu và hóa đơn theo số lượng, đơn giá, tổng tiền. Ghi riêng hàng đã nhận chưa có hóa đơn, chứng từ chưa khớp và khoản đã trả có xác nhận.
3. Cuối tuần, đối chiếu bảng công với nhật ký, ca máy và xác nhận của chỉ huy. Tập hợp chi phí vật liệu, nhân công, máy và chi phí chung theo mã dự toán, nêu khoản chưa rõ cơ sở phân bổ.
4. Theo từng mã tạm ứng, tính số còn phải đối chiếu bằng số dư đầu cộng khoản ứng mới, trừ chứng từ quyết toán đã duyệt và tiền đã nộp lại. Tách khoản đang chờ bổ sung khỏi số đã duyệt.
5. Cuối kỳ, đối chiếu sổ quỹ với thủ quỹ, số đã chuyển với chứng từ ngân hàng và công nợ với nhà cung cấp. Lập bảng chi phí so với ngân sách, đính kèm danh sách chứng từ thiếu và chuyển bộ hồ sơ có phân quyền cho kế toán tổng hợp.

## Kiểm tra và chuyển giao

Tách chứng từ trùng, thiếu phê duyệt, lệch số tiền hoặc có thay đổi bất thường về tài khoản nhận. Báo kế toán trưởng xác minh, không tự ghi sổ, chuyển tiền hay kết luận về khấu trừ thuế.

Chỉ huy trưởng xác nhận nội dung chi, thủ quỹ và kho đối chiếu chứng từ. Kế toán tổng hợp tiếp nhận, kế toán trưởng hoặc người được phân quyền xem xét hạch toán và thanh toán.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà tạm ứng TU-08, chứng từ chi HD-08 và số chưa giải trình trong kỳ K5.

1. Khớp phiếu chi, người nhận, dự án, kỳ, chứng từ quyết toán và hoàn trả. Phân loại khoản chờ chứng từ và số chưa giải trình.
2. Dùng [site-advance-review](../site-advance-review/SKILL.md) với `site_advance_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi sổ TU-08 cùng chứng từ đã duyệt, tiền nộp lại và đối chiếu công nợ được không?”
3. **Ca thử** · Dư ban đầu 30 − 21 − 4 = 5 triệu đồng. Sửa khoản đã duyệt còn 20 triệu đồng thì dư 6 triệu, trong đó 3 triệu chờ và 3 triệu chưa giải trình.
4. **Dòng cần kiểm** · `HD-08`. HD-08 ghi công trình khác. Trả người lập kiểm mã công trình theo phiếu và hóa đơn trước khi giảm dư. Người kiểm phụ trách là Thủ quỹ và kế toán trưởng. HD-08 sửa chi đã duyệt còn 20 triệu đồng, đối chiếu công nợ 6 triệu đồng. Lặp phiếu không trừ thêm. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Bảng đối chiếu tạm ứng** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Kỳ` | Kỳ kế toán |  |
| `Mã công trình` | Công trình hạch toán |  |
| `Mã chi phí` | Khoản mục chi phí |  |
| `Mã tạm ứng` | Tham chiếu phiếu ứng |  |
| `Mã đối tượng` | Đối tượng nhận ứng |  |
| `Số chứng từ` | Chứng từ đối chiếu |  |
| `Dư đầu kỳ` | Số dư chuyển sang |  |
| `Ứng trong kỳ` | Phát sinh ứng |  |
| `Đã duyệt` | Chi phí đã duyệt quyết toán |  |
| `Đã nộp lại` | Tiền hoàn trả có chứng từ |  |
| `Dư cần đối chiếu` | Số dư cuối kỳ cần rà |  |
| `Chờ bổ sung` | Danh sách thiếu chứng từ |  |

**Ví dụ giả định** · Phiếu TU-02 đầu kỳ 0 đồng, ứng 5 triệu đồng, đã duyệt 3 triệu và nộp lại 1 triệu. Ghi dư cần đối chiếu 1 triệu đồng.

## Ca kiểm thử giả định

> Mã ứng TU-08 đầu kỳ bằng 0, đã ứng 30 triệu đồng. Có 21 triệu đồng chứng từ được duyệt, 3 triệu đồng còn chờ bổ sung và 4 triệu đồng đã nộp lại quỹ. Tính số còn phải đối chiếu.

Dư cần đối chiếu của TU-08 là 5 triệu đồng. Tách 3 triệu đồng có chứng từ chờ bổ sung và 2 triệu đồng chưa có diễn giải. Ghi rõ khoản đã nộp lại để tránh trừ hai lần.
