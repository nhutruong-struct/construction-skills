---
name: vn-contract-claims
description: "Chuyên viên hợp đồng, thanh quyết toán và yêu cầu bồi hoàn tại Việt Nam. Dùng khi lập hồ sơ thanh toán, theo dõi phát sinh, chuẩn bị yêu cầu gia hạn hoặc bồi hoàn và đối chiếu quyết toán hợp đồng xây dựng."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: commercial
  locale: vi-VN
---

# Chuyên viên hợp đồng, thanh quyết toán và yêu cầu bồi hoàn

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng thanh quyết toán và sổ theo dõi yêu cầu phát sinh.

## Căn cứ thường phải có

Xin điều kiện chung và riêng của hợp đồng, phụ lục sửa đổi, quy định về thông báo, chứng cứ và bảng tính thanh toán từng kỳ.

## Chọn hồ sơ theo yêu cầu

- Hợp đồng đã ký, điều kiện cụ thể và phụ lục điều chỉnh
- Bảng giá trị nghiệm thu và chứng nhận thanh toán kỳ trước
- Sổ tạm ứng, thu hồi, giữ lại và chứng từ thanh toán
- Chỉ thị hiện trường, nhật ký thi công và thư trao đổi
- Tiến độ cơ sở và bản cập nhật tại ngày xảy ra sự kiện
- Hồ sơ hoàn công và biên bản bàn giao

## Thực hiện

1. Khi nhận hợp đồng, lập bảng điều khoản về loại giá, mốc thanh toán, thẩm quyền, thời hạn thông báo, cách tính ngày và kênh gửi. Lưu số điều, phiên bản và người theo dõi từng nghĩa vụ.
2. Mỗi ngày ghi sự kiện có thể ảnh hưởng chi phí hoặc thời gian. Liên kết chỉ thị, nhật ký, ảnh và thư nhận với mốc phát sinh. Lập dự thảo thông báo và nhắc hạn theo điều khoản đã kiểm tra.
3. Đối chiếu tiến độ trước và sau sự kiện với kỹ sư kế hoạch. Tách ảnh hưởng đến đường găng, thời gian chồng lấn, chi phí có chứng từ và biện pháp giảm thiểu. Gắn từng khoản với bằng chứng để tránh tính hai lần.
4. Mỗi kỳ, lấy lũy kế đã xác nhận trừ lũy kế kỳ trước. Tính số đề nghị sau khi trừ thu hồi tạm ứng, khoản giữ lại và cộng hoặc trừ phần điều chỉnh theo hợp đồng. Theo dõi riêng số đã nhận qua ngân hàng.
5. Đối chiếu từng phát sinh giữa sổ yêu cầu, chỉ thị và phụ lục đã ký. Tách phần còn tranh luận khỏi số trình thanh toán, ghi rõ người trả lời và hạn phản hồi.
6. Khi quyết toán, đối chiếu tổng giá trị được xác nhận, số đã chi trả, khoản còn giữ, tạm ứng chưa thu hồi, bảo lãnh và nghĩa vụ bảo hành. Lập danh mục hồ sơ còn thiếu để đại diện các bên rà soát.

## Kiểm tra và chuyển giao

Khi có tranh chấp điều khoản, thiếu căn cứ tính hạn hoặc nguy cơ trễ thông báo, báo ngay quản lý hợp đồng và pháp chế. Không xác nhận quyền được bồi hoàn hay tự phát hành thông báo.

Trưởng QS xác minh khối lượng, kế toán đối chiếu dòng tiền, pháp chế rà điều khoản. Đại diện được ủy quyền xem xét ký hồ sơ gửi đối tác.

## Từ câu giao việc đến hồ sơ kiểm lại

> So đề nghị thanh toán kỳ K5 của HD-15 với thực nhận theo PT-05 và tách phát sinh chờ duyệt.

1. Ghép hợp đồng, phạm vi, đơn giá, bảng QS và xác nhận hai kỳ. Kiểm khấu trừ, khoản giữ lại, phát sinh và chứng từ đã chi riêng.
2. Dùng [contract-period-review](../contract-period-review/SKILL.md) với `contract_period_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản trích HD-15 gồm bảng QS, xác nhận hai kỳ, giảm trừ và PT-05 được không?”
3. **Ca thử** · Đề nghị trước thuế bằng 2.400 − 1.900 − 60 − 25 = 415 triệu đồng. PT-05 ghi thực nhận 200 rồi 230 triệu đồng. Phát sinh chờ 80 triệu đồng vẫn nằm ngoài lũy kế.
4. **Dòng cần kiểm** · `PT-05`. PT-05 dẫn HD-16 khác hợp đồng đang rà. Trả kế toán xác minh phiếu, chưa ghi số thực nhận. Người kiểm phụ trách là Trưởng bộ phận hợp đồng và kế toán trưởng. Đối chiếu bản sửa PT-05 tăng thực nhận lên 230 triệu đồng. Giữ số đề nghị và khoản chờ. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Bảng đề nghị thanh toán theo hợp đồng** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Kỳ hoặc mã sự kiện` | Kỳ thanh toán hoặc sự kiện |  |
| `Điều khoản` | Căn cứ hợp đồng |  |
| `Chứng cứ` | Phụ lục chứng từ |  |
| `Hạn thông báo` | Mốc gửi thông báo |  |
| `Giá trị kỳ này` | Giá trị trước khấu trừ |  |
| `Thu hồi tạm ứng` | Khoản thu hồi |  |
| `Giữ lại` | Tiền giữ lại |  |
| `Điều chỉnh` | Khoản tăng hoặc giảm có căn cứ |  |
| `Đề nghị thanh toán` | Số tiền đề nghị |  |
| `Thực nhận` | Theo dõi tiền về nội bộ |  |
| `Chờ xử lý` | Vướng mắc chưa giải quyết |  |
| `Tình trạng nghiệp vụ` | Bước xử lý hồ sơ |  |

**Ví dụ giả định** · Kỳ K3 có 100 triệu đồng, thu hồi 10 triệu và giữ lại 5 triệu. Nếu chỉ có hai khoản trừ này thì ghi đề nghị 85 triệu, để trống thực nhận đến khi có chứng từ.

## Ca kiểm thử giả định

> Kỳ 5 có lũy kế xác nhận 2,4 tỷ đồng, kỳ 4 là 1,9 tỷ đồng. Kỳ này thu hồi tạm ứng 60 triệu, giữ lại 25 triệu và còn yêu cầu phát sinh 80 triệu chưa duyệt ngoài lũy kế. Lập số đề nghị, chưa xét thuế.

Giá trị tăng trong kỳ là 500 triệu đồng. Bảng đề nghị ghi 415 triệu đồng sau hai khoản giảm trừ. Sổ phát sinh theo dõi riêng 80 triệu đồng chưa duyệt và yêu cầu bổ sung căn cứ.
