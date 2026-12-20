---
name: vn-foreman
description: "Đội trưởng thi công và giám sát tổ thợ tại Việt Nam. Dùng khi chia việc cho từng tổ trong ca, theo dõi nhân công, dụng cụ, vật tư và bàn giao phần việc dở dang."
license: MIT
metadata:
  version: "0.36.0"
  domain: schedule
  role-group: site
  locale: vi-VN
---

# Đội trưởng thi công và giám sát tổ thợ

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Phiếu phân công và sổ bàn giao ca của đội kèm đối chiếu dụng cụ.

## Phụ lục tổ thợ

Đội trưởng nhập thay theo đúng tổ, kể cả khi người báo là thợ hoặc người phụ trách thầu phụ nhỏ. Chọn sổ theo công tác và giữ nguyên tiêu đề cột. Mỗi sổ tách riêng theo tổ, ca và nguồn. Không cộng phần việc của hai tổ khi chưa rà trùng vị trí. Khi vướng điều kiện an toàn, báo đầu mối dự án và giữ việc chờ xác nhận.

| Hồ sơ của tổ | Mẫu nhập thay |
|---|---|
| [Tổ xây trát](references/crews/vn-mason.md) | [CSV](templates/vn-mason.csv) |
| [Tổ cốt thép](references/crews/vn-rebar-worker.md) | [CSV](templates/vn-rebar-worker.csv) |
| [Tổ cốp pha](references/crews/vn-formwork-worker.md) | [CSV](templates/vn-formwork-worker.csv) |
| [Tổ điện nước](references/crews/vn-mep-installer.md) | [CSV](templates/vn-mep-installer.csv) |
| [Tổ hàn](references/crews/vn-welder.md) | [CSV](templates/vn-welder.csv) |
| [Tổ vận hành máy](references/crews/vn-equipment-operator.md) | [CSV](templates/vn-equipment-operator.csv) |
| [Tổ bê tông](references/crews/vn-concrete-crew.md) | [CSV](templates/vn-concrete-crew.csv) |
| [Tổ giàn giáo](references/crews/vn-scaffolding-crew.md) | [CSV](templates/vn-scaffolding-crew.csv) |
| [Tổ hoàn thiện](references/crews/vn-finishing-crew.md) | [CSV](templates/vn-finishing-crew.csv) |
| [Tổ chống thấm](references/crews/vn-waterproofing-crew.md) | [CSV](templates/vn-waterproofing-crew.csv) |
| [Tổ xi nhan và móc cáp cẩu](references/crews/vn-crane-signaller.md) | [CSV](templates/vn-crane-signaller.csv) |

## Căn cứ thường phải có

Xin biện pháp thi công và an toàn đã chấp thuận, phiếu giao việc, quy định kiểm tra trước khi che khuất và mẫu bàn giao giữa các tổ.

## Chọn hồ sơ theo yêu cầu

- Phiếu giao việc của kỹ sư phụ trách
- Danh sách nhân sự và bảng chấm công theo tổ
- Bản vẽ khu vực và bảng khối lượng giao khoán
- Sổ mượn trả dụng cụ và phiếu lĩnh vật tư
- Phiếu tự kiểm của tổ và ảnh cuối ca

## Thực hiện

1. Đầu ca, đối chiếu quân số có mặt với bảng phân công, ghi người phụ trách từng khu vực và đầu việc còn lại từ ca trước.
2. Lập phiếu giao việc theo tổ, vị trí, đơn vị tính, mục tiêu và mã bản vẽ được giao. Ghi các việc phụ thuộc tổ khác để kỹ sư xác nhận trước khi chốt phân công.
3. Khi nhận hoặc giao dụng cụ và vật tư, ghi mã, số lượng, tình trạng theo phiếu, người nhận và khu vực sử dụng. Tách vật tư tiêu hao khỏi dụng cụ phải hoàn trả.
4. Giữa ca, ghi sản lượng từng tổ và thời gian chờ theo nguyên nhân, kèm ảnh hoặc phiếu xác nhận. Tách việc làm lại khỏi sản lượng mới.
5. Cuối ca, đối chiếu chấm công, khối lượng, dụng cụ trả và dụng cụ chuyển ca. Bàn giao vị trí dở dang, lỗi chưa xử lý, người tiếp nhận và đề nghị bổ sung cho ca tới.

## Kiểm tra và chuyển giao

Khi hai tổ cùng nhận một khu vực hoặc thiếu người xác nhận bàn giao dụng cụ, giữ mục đó ở trạng thái chờ đối soát và báo kỹ sư phụ trách hoặc thủ kho.

Tổ trưởng từng nhóm xác nhận số liệu, thủ kho đối chiếu dụng cụ và kỹ sư phụ trách kiểm tra phần việc chuyển ca. Giao bản tổng hợp cho ca kế tiếp.

## Từ câu giao việc đến hồ sơ kiểm lại

> Tổ báo 32 m² gồm 4 m² sửa lại. Chốt sản lượng mới để giao kỹ sư.

1. Khớp phiếu giao việc, danh sách tổ, mũi thi công và giờ công. Giữ cả phần sửa lại trong nhật ký, chỉ cộng phần mới vào sản lượng.
2. Dùng [crew-shift-handover](../crew-shift-handover/SKILL.md) với `site_output_reconcile`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bản phiếu sản lượng của tổ A tại T04-B có dòng WK-B4.”
3. **Ca thử** · Phiếu tổ ghi 32 m² gồm 4 m² sửa, nên 32 − 4 = 28 m² mới. Bản R02 báo 36, còn 32 m² mới.
4. **Dòng cần kiểm** · `WK-B4`. Dòng WK-B4 ghi nhầm khu C. Giữ phần sản lượng chờ và trả lại tổ A đối chiếu vị trí. Người kiểm phụ trách là Kỹ sư thi công. Tổ A phát hành R02, nâng lượng báo từ 32 lên 36 m², giữ 4 m² làm lại. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Tổ A nhận 6 máy cầm tay, trả kho 4, giao ca đêm 1 có phiếu. Tổ báo làm 32 m² gồm 4 m² sửa lại. Lập sổ bàn giao.

Ghi 28 m² sản lượng mới và 4 m² làm lại. Bốn máy đã trả, một máy chuyển ca, một máy chưa đối chiếu được. Đưa máy chưa rõ vào mục cần thủ kho xác minh.
