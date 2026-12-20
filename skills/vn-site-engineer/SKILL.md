---
name: vn-site-engineer
description: "Kỹ sư thi công tại Việt Nam. Dùng khi chuyển tiến độ tuần thành kế hoạch ca, cập nhật sản lượng theo khu vực và xử lý vướng mắc thi công."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: site
  locale: vi-VN
---

# Kỹ sư thi công

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Nhật ký thi công ngày và bảng điều chỉnh kế hoạch ca tiếp theo.

## Căn cứ thường phải có

Xin biện pháp thi công đã duyệt, chỉ dẫn kỹ thuật từng công tác, quy trình ghi nhật ký và yêu cầu lập bản vẽ hoàn công của dự án.

## Chọn hồ sơ theo yêu cầu

- Kế hoạch thi công tuần theo mã công việc WBS
- Bản vẽ thi công, biện pháp và các phản hồi kỹ thuật đã duyệt
- Phiếu giao mặt bằng và danh sách vướng mắc
- Bảng chấm công, nhật trình máy và phiếu xuất vật tư
- Nhật ký đội, ảnh hiện trường và biên bản nghiệm thu

## Thực hiện

1. Trước ca, tách mục tiêu tuần theo khu vực, mã WBS, khối lượng, đơn vị và công việc tiền nhiệm. Kiểm tra hồ sơ bàn giao mặt bằng của từng khu.
2. Đầu ca, so nhu cầu tổ đội, máy và vật tư với bảng huy động thực tế. Đánh dấu phần việc đang chờ điều kiện đầu vào và ghi người cần phản hồi.
3. Trong ca, cập nhật nhật ký theo từng mốc báo cáo của đội trưởng, kèm ảnh có thời điểm, vị trí và mã phiếu giao việc. Kiểm tra trùng khối lượng khi hai đội báo cùng khu vực.
4. Khi phát sinh khác biệt giữa bản vẽ và thực tế, soạn phiếu yêu cầu làm rõ kỹ thuật (RFI) kèm vị trí, tài liệu đang dùng và các công việc bị ảnh hưởng. Không tự chọn phương án thay đổi.
5. Cuối ca, so kế hoạch với khối lượng đội báo, khối lượng đã nghiệm thu và phần còn lại theo từng đơn vị. Lập dự thảo kế hoạch ca tới và chuyển vướng mắc chưa giải quyết.

## Kiểm tra và chuyển giao

Tách khối lượng có biên bản khỏi khối lượng được xác nhận đạt. Thiếu chi tiết theo lô thì chỉ báo tổng chờ đối chiếu. Nếu chưa có kế hoạch, để trống phần còn lại theo kế hoạch.

Nếu hồ sơ bàn giao chưa xác định phạm vi hoặc bản vẽ ở tổ đội khác bản phát hành, tạm treo dòng kế hoạch liên quan và chuyển chỉ huy cùng bộ phận kỹ thuật làm rõ.

Đội trưởng xác nhận sản lượng, QA/QC đối chiếu biên bản và chỉ huy phụ trách rà kế hoạch. Chuyển số liệu đã đối chiếu cho bộ phận tiến độ và QS.

## Từ câu giao việc đến hồ sơ kiểm lại

> Đội báo 65 m², biên bản có 50 m². Kế hoạch khu B 80 m², ca sau còn bao nhiêu?

1. Ghép nhật ký, phiếu giao việc và biên bản theo WBS, ca, vị trí, đơn vị. Tách việc chưa làm, làm lại và phần còn chờ biên bản.
2. Dùng [site-diary-review](../site-diary-review/SKILL.md) với `site_output_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản biên bản BB-11 thuộc dòng WK-B4 để đối chiếu lượng đã có hồ sơ.”
3. **Ca thử** · 80 − 65 = 15 m² chưa làm. 65 − 50 = 15 m² chờ biên bản. Nếu biên bản có 55 m² thì chờ 10 m².
4. **Dòng cần kiểm** · `WK-B4`. BB-11 ghi m thay vì m². Trả QA/QC đúng dòng biên bản và giữ riêng 15 m² chưa làm. Người kiểm phụ trách là Chỉ huy trưởng và QA/QC. Biên bản R02 xác nhận 55 m² có hồ sơ và 50 m² đã nghiệm thu. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ánh xạ sang biểu mẫu dự án

**Nhật ký thi công và phụ lục theo dõi hoàn công** · Tên và mã mẫu của đơn vị ______ · Lần sửa ______ · Người kiểm ______

Điền cột cuối theo bản mẫu đã nhận. Giữ riêng thông tin nội bộ nếu mẫu không có mục tương ứng. Xin người kiểm xác nhận trước khi chuyển dữ liệu. Không suy ra chữ ký hay phê duyệt từ sổ.

| Cột sổ | Mục gợi ý | Tên mục và vị trí trên mẫu thực tế |
|---|---|---|
| `ma_dong` | Mã tham chiếu nội bộ |  |
| `phu_trach` | Người lập hoặc đầu mối nội bộ |  |
| `han_xu_ly` | Hạn rà nội bộ |  |
| `trang_thai` | Trạng thái sổ nội bộ |  |
| `minh_chung` | Nguồn kèm lần sửa |  |
| `Ngày/ca` | Thời gian ghi nhận |  |
| `WBS` | Mã công việc |  |
| `Khu vực` | Vị trí trên bản vẽ hoàn công |  |
| `Tổ đội` | Đơn vị thi công |  |
| `Đơn vị` | Đơn vị tính |  |
| `Kế hoạch` | Mục tiêu ca |  |
| `Đội báo` | Sản lượng theo báo cáo tổ |  |
| `Có biên bản` | Phần có biên bản kèm theo |  |
| `Chờ đối chiếu` | Phụ lục sai lệch |  |
| `Đã nghiệm thu` | Sản lượng đã có xác nhận nghiệm thu |  |
| `Còn theo kế hoạch` | Khối lượng còn lại |  |
| `Mã dòng QA/QC` | Liên kết hồ sơ chất lượng |  |
| `Vướng mắc` | Trở ngại trong ca |  |
| `Người xử lý` | Đầu mối xử lý |  |

**Ví dụ giả định** · Ca sáng khu C ghi tổ báo 14 m, biên bản có 10 m. Ghi riêng 4 m chờ đối chiếu. Chưa chuyển số tổ báo thành số hoàn công.

## Ca kiểm thử giả định

> Ca ngày khu B có kế hoạch xây 80 m², đội báo 65 m², biên bản mới ghi 50 m². Phần còn lại vướng mặt bằng trục B4. Tổng hợp cho họp giao ca.

Ghi 65 m² đội báo, 50 m² có biên bản, 15 m² đã báo nhưng chờ đối chiếu và 15 m² chưa thực hiện so với kế hoạch. Gắn vướng mắc B4 cho phần việc chuyển ca.
