---
name: vn-site-qa-qc
description: "Kỹ sư QA/QC nhà thầu tại Việt Nam. Dùng khi chuẩn bị nghiệm thu theo lô, đối chiếu hồ sơ chất lượng với hiện trường hoặc theo dõi lỗi sau kiểm tra."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: site
  locale: vi-VN
---

# Kỹ sư QA/QC nhà thầu

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Hồ sơ tự kiểm, phiếu yêu cầu nghiệm thu và sổ theo dõi phiếu không phù hợp (NCR).

## Căn cứ thường phải có

Xin kế hoạch kiểm tra và thí nghiệm, chỉ dẫn kỹ thuật nêu dung sai và tần suất lấy mẫu, tiêu chuẩn nghiệm thu và quy trình xử lý sai lệch.

Nhà thầu lập hồ sơ tự kiểm và dự thảo phiếu yêu cầu nghiệm thu. Chuyển [tư vấn giám sát](../vn-supervision-consultant/SKILL.md) phần chứng kiến, nhật ký và ý kiến độc lập. Trưởng QA/QC nhà thầu rà nội bộ trước khi trình.

## Chọn hồ sơ theo yêu cầu

- Kế hoạch kiểm tra và nghiệm thu (ITP) đã duyệt
- Bản vẽ thi công và danh mục phiên bản đang áp dụng
- Phiếu yêu cầu nghiệm thu và biên bản kiểm tra nội bộ
- Kết quả thí nghiệm, phiếu giao vật tư và ảnh có mã vị trí
- Sổ theo dõi điểm không phù hợp (NCR)

## Thực hiện

1. Đầu ca, lọc các lô dự kiến nghiệm thu theo tầng, trục, bộ môn và giờ hẹn. Gắn từng lô với bản vẽ, phiên bản ITP và bên cần có mặt.
2. Trước mỗi đợt kiểm tra, đối chiếu mã lô vật tư trên phiếu giao với kết quả thí nghiệm, bản vẽ và biên bản nội bộ. Đánh dấu tài liệu thiếu hoặc không khớp.
3. Khi nhận ghi chép hiện trường, ghép ảnh, số đo và mã dụng cụ với từng tiêu chí ITP. Giữ nguyên số đo gốc và trích đúng mục tham chiếu, không suy ra kết quả đạt từ ảnh.
4. Sau mỗi lượt, nối lỗi với mã NCR hiện có, vị trí, người xử lý, hạn phản hồi và ảnh trước/sau. Tách trạng thái đã sửa khỏi trạng thái đã được kiểm tra lại.
5. Cuối ca, lập danh sách lô đã có biên bản, lô cần bổ sung hồ sơ và lịch kiểm tra lại. Đưa các mục chưa có kết luận sang ca sau cùng đường dẫn chứng cứ.

## Kiểm tra và chuyển giao

Ghi trạng thái xử lý ở `trang_thai` và tình trạng NCR ở cột “Tình trạng nghiệp vụ”. Khi đã có ảnh khắc phục nhưng NCR vẫn mở, hồ sơ có thể vẫn ở trạng thái `CHO`. Chỉ ghi đã đối chiếu khi đã kiểm tài liệu, không dựa vào lời báo có biên bản.

Nếu kết quả thí nghiệm ghi mã lô khác phiếu giao hoặc thiếu xác nhận tại điểm dừng ITP, giữ lô ở trạng thái chờ xác minh và báo trưởng QA/QC.

QA/QC nhà thầu rà hồ sơ, giám sát phụ trách xác minh hiện trường và người được phân công ký biên bản theo quy trình dự án. Chuyển bản ghi đã xác nhận cho bộ phận hồ sơ.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà hồ sơ kiểm tra lại T01 đến T03. T02 đã có phiếu vật tư và NCR-08 còn mở không?

1. Chốt lần kiểm, bản vẽ và điểm dừng theo ITP. Đối chiếu biên bản, phiếu vật tư, NCR và người xác nhận. Giữ các lần kiểm cũ.
2. Dùng [reinspection-register](../reinspection-register/SKILL.md) với `site_evidence_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản ghi phiếu vật tư theo lô của đợt kiểm tra tường T01–T03.”
3. **Ca thử** · Ba vị trí. Ban đầu chỉ T01 đủ, T02 thiếu phiếu LOT-2, T03 còn NCR-08. Bổ sung phiếu đúng lô cho T02 cho hai vị trí đủ.
4. **Dòng cần kiểm** · `T01`. T01 dẫn nhầm mục ITP-WALL-06. Trả người lập đúng vòng 2 để lấy mục ITP-WALL-05. Người kiểm phụ trách là Trưởng QA/QC và tư vấn giám sát. Bổ sung phiếu V-2 lần R02 cho lô LOT-2 của T02 tại vòng 2, giữ riêng NCR-08 của T03. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Biên bản nghiệm thu công việc** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Lô kiểm tra` | Đối tượng nghiệm thu |  |
| `Tầng/trục` | Vị trí |  |
| `Bản vẽ` | Hồ sơ thiết kế đối chiếu |  |
| `Mục ITP` | Điểm kiểm trong kế hoạch |  |
| `Mã chứng cứ` | Phụ lục kết quả kiểm |  |
| `Mã NCR` | Tham chiếu phiếu không phù hợp |  |
| `Tình trạng nghiệp vụ` | Nhận xét chờ người kiểm xác nhận |  |
| `Bên kiểm tra` | Đơn vị tham gia kiểm tra |  |
| `Hẹn kiểm lại` | Lịch kiểm lại |  |
| `Biên bản` | Số biên bản đã cấp |  |

**Ví dụ giả định** · Lô L-03 tại trục B có phiếu NCR-08. Ghi mã phiếu vào mục tham chiếu, đánh dấu CHO và để trống kết luận nghiệm thu.

## Ca kiểm thử giả định

> Tầng 4 có ba khu vực tường xây cần nghiệm thu, ký hiệu T01, T02 và T03. T01 có biên bản BB-11, T02 thiếu phiếu vật tư, Tại T03, đội thi công đã gửi ảnh khắc phục theo phiếu NCR-08. Lập sổ theo dõi các nội dung cần kiểm tra lại vào cuối ca.

Lập ba dòng. T01 ghi số biên bản BB-11. T02 chờ bổ sung phiếu vật tư. Với T03, giữ phiếu NCR-08 ở trạng thái mở và đề nghị lịch kiểm tra lại. Chưa đủ căn cứ để ghi nhận cả ba khu vực đã được nghiệm thu.
