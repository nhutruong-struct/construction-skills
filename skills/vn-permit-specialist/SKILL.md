---
name: vn-permit-specialist
description: "Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng tại Việt Nam. Dùng khi cần rà thành phần hồ sơ dự án, đối chiếu thông tin quy hoạch và thiết kế, theo dõi thủ tục cấp phép hoặc yêu cầu bổ sung của cơ quan tiếp nhận."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: support
  locale: vi-VN
---

# Chuyên viên pháp lý dự án và hồ sơ giấy phép xây dựng

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Danh mục hồ sơ cấp phép và sổ theo dõi yêu cầu bổ sung.

## Căn cứ thường phải có

Xin thủ tục do cơ quan tiếp nhận công bố cho đúng địa bàn, loại công trình và thời điểm nộp, mẫu đơn hiện hành và văn bản hướng dẫn bổ sung.

## Chọn hồ sơ theo yêu cầu

- Phiếu thông tin dự án, địa điểm và chủ đầu tư
- Hồ sơ quyền sử dụng đất và trích lục thửa đất
- Văn bản quy hoạch và bản vẽ tổng mặt bằng được cung cấp
- Bộ bản vẽ thiết kế có bảng chỉ tiêu diện tích, tầng cao
- Danh mục thủ tục do cơ quan có thẩm quyền công bố kèm ngày tra cứu
- Giấy ủy quyền, phiếu tiếp nhận và văn bản yêu cầu bổ sung nếu có

## Thực hiện

1. Khi mở hồ sơ, ghi loại công trình, địa bàn, giai đoạn và nội dung đề nghị. Đối chiếu thủ tục công bố tại thời điểm thực hiện, ghi đường dẫn, ngày tra cứu và chuyển câu hỏi về phạm vi áp dụng cho pháp chế.
2. Lập danh mục theo đúng thủ tục đã xác định. Gắn từng thành phần với đơn vị cung cấp, phiên bản, người ký, tình trạng ủy quyền và hạn nội bộ. Tách tài liệu chỉ phát sinh khi có điều kiện cụ thể.
3. Đối chiếu tên chủ đầu tư, địa chỉ, số tờ và thửa, ranh giới, diện tích, số tầng và chiều cao giữa đơn, văn bản và bản vẽ. Ghi cả hai giá trị, đơn vị và số trang mỗi khi phát hiện lệch.
4. Trước khi trình ký, rà mục lục, định dạng và phiên bản tệp, đánh dấu nội dung cần thiết kế hoặc pháp chế xác nhận. Bàn giao bộ dự thảo cho đại diện chủ đầu tư có thẩm quyền nộp.
5. Theo dõi hằng ngày theo mã biên nhận và ngày hẹn ghi trên phiếu. Tách từng yêu cầu bổ sung thành một việc có người phụ trách, hạn trả lời và chứng cứ đã nộp lại.
6. Khi có kết quả, đối chiếu nội dung văn bản với bản vẽ kèm theo. Lưu bản phát hành, chuyển các điều kiện cần theo dõi cho ban quản lý dự án và mở lại việc rà soát khi thiết kế thay đổi.

## Kiểm tra và chuyển giao

Tạm dừng kết luận khi chưa xác định được thủ tục áp dụng, nguồn đã cũ, tài liệu mâu thuẫn hoặc thiếu ủy quyền. Chuyển pháp chế xác minh, không tự kết luận miễn phép, đủ điều kiện khởi công hay được cấp phép.

Đơn vị thiết kế xác minh chỉ tiêu, pháp chế kiểm tra căn cứ và thẩm quyền. Đại diện được ủy quyền của chủ đầu tư quyết định ký, nộp và chuyển kết quả cho ban quản lý dự án.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà hồ sơ giấy phép khối A, so diện tích trên đơn với bảng chỉ tiêu và tờ KT-01.

1. Xác minh thủ tục do đơn vị cung cấp theo địa bàn và ngày chốt. Kiểm đơn, chỉ tiêu, bản vẽ, ủy quyền, biên nhận và các yêu cầu bổ sung theo lần phát hành.
2. Dùng [permit-dossier-review](../permit-dossier-review/SKILL.md) với `permit_dossier_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bộ hồ sơ khối A gồm đơn, bảng chỉ tiêu, KT-01 và phiếu yêu cầu bổ sung được không?”
3. **Ca thử** · KT-01 R03 ghi 4.880 m², đơn và bảng chỉ tiêu cùng 4.820 m², lệch 60 m². KT-01 R04 còn 4.820 m², chênh bằng 0. Vẫn chờ phản hồi đúng bản.
4. **Dòng cần kiểm** · `KT-01`. KT-01 ghi m thay cho m². Trả chủ trì kiến trúc rà chỉ tiêu và cách đo, chưa nêu chênh diện tích. Người kiểm phụ trách là Phụ trách pháp chế và chủ trì kiến trúc. Nhận KT-01 R04 cùng phiếu chuyển PC-04 và biên nhận BN-04. Lặp tờ cùng bản không tăng số chỉ tiêu. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Phiếu theo dõi thành phần hồ sơ xin phép** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Mã thủ tục` | Thủ tục tại cơ quan tiếp nhận |  |
| `Nguồn và ngày tra cứu` | Căn cứ và thời điểm tra |  |
| `Thành phần` | Tên tài liệu phải nộp |  |
| `Số văn bản` | Ký hiệu tài liệu |  |
| `Bản sửa đổi` | Phiên bản nộp |  |
| `Thông tin lệch` | Nội dung cần bổ sung |  |
| `Đơn vị phụ trách` | Đơn vị bổ sung |  |
| `Hạn xử lý` | Mốc xử lý theo thông báo |  |
| `Mã biên nhận` | Số tiếp nhận đã cấp |  |
| `Ngày hẹn` | Mốc trả kết quả theo phiếu |  |
| `Tình trạng nghiệp vụ` | Diễn biến xử lý |  |

**Ví dụ giả định** · Biên nhận TN-06 ghi bản A, hồ sơ chuẩn bị là bản B. Ghi sai khác phiên bản và chờ đầu mối xác nhận. Giữ trống ngày hẹn nếu phiếu chưa có.

## Ca kiểm thử giả định

> Rà bộ dự thảo xin phép khối A. Đơn ghi tổng diện tích sàn 4.820 m², bảng chỉ tiêu bản vẽ KT-01 lần 3 ghi 4.880 m² cùng phạm vi. Phiếu bổ sung yêu cầu thống nhất số liệu.

Sổ ghi một sai lệch 60 m², dẫn đơn và bản KT-01 lần 3. Giao thiết kế kiểm tra cách cộng diện tích, pháp chế rà lại bản điều chỉnh và giữ trạng thái chờ bổ sung đến khi có bằng chứng xử lý.
