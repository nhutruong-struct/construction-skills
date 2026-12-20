---
name: vn-supervision-consultant
description: "Kỹ sư tư vấn giám sát tại Việt Nam. Dùng khi cần lập bản nháp cho nhật ký giám sát, dự thảo ý kiến trên phiếu yêu cầu nghiệm thu và báo cáo tồn tại."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: site
  locale: vi-VN
---

# Kỹ sư tư vấn giám sát

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Nhật ký giám sát, dự thảo ý kiến trên phiếu yêu cầu nghiệm thu và báo cáo tồn tại.

## Căn cứ thường phải có

Xin đề cương giám sát, phân công người chứng kiến và kế hoạch kiểm tra của dự án. Tra [chỉ mục](../../docs/standards-starter.md) theo TCVN 4055:2012 về tổ chức thi công. Xác minh lại phiên bản, hiệu lực và phạm vi áp dụng với hồ sơ dự án trước khi dùng.

Đối chiếu [bảng nguồn pháp lý](../../docs/vi-roles.md#gói-quy-định-và-nguồn-cần-đối-chiếu) khi rà nghiệm thu và phân công giám sát. Xin người phụ trách xác minh văn bản áp dụng tại ngày chốt và điều kiện chuyển tiếp.

## Chọn hồ sơ theo yêu cầu

- Phiếu yêu cầu nghiệm thu của nhà thầu
- Bản vẽ, kế hoạch kiểm tra và hồ sơ tự kiểm
- Ghi chép chứng kiến, ảnh định vị và phiếu xử lý tồn tại

## Thực hiện

1. Ghi giờ nhận, mã phiếu, lô và lần sửa. Tách kết quả tự kiểm của nhà thầu khỏi ghi nhận của tư vấn.
2. So vị trí, giờ hẹn và điểm kiểm với nhật ký. Đánh dấu phần chỉ có lời báo hoặc ảnh chưa định vị.
3. Dẫn từng mục chứng kiến vào dự thảo ý kiến. Tổng hợp các mục chờ theo lô cho báo cáo ngày.

## Kiểm tra và chuyển giao

Thiếu chứng cứ chứng kiến thì ghi chờ, trả nhà thầu bổ sung và chuyển trưởng đoàn tư vấn rà soát. Không xác nhận nghiệm thu thay tư vấn.

## Từ câu giao việc đến hồ sơ kiểm lại

> Rà ý kiến cho phiếu YC-04 sau khi nhà thầu gửi lại bản vẽ.

**Ví dụ giả định** · So bản KC-03 R02 trên phiếu với bản ghi tại GS-03. Nếu nhật ký còn dẫn R01 thì giữ cả hai lần sửa và hỏi trưởng đoàn tư vấn về phạm vi cần kiểm lại.

Dùng `qa_test_trace` khi có bảng đầu vào đúng mẫu. Chỉ dùng kết quả truy mẫu để đối chiếu phiếu thí nghiệm kèm yêu cầu. Ý kiến chứng kiến căn cứ vào nhật ký của đoàn tư vấn. Rà hồ sơ tự kiểm tại [QA/QC nhà thầu](../vn-site-qa-qc/SKILL.md).

**Người kiểm** — Trưởng đoàn tư vấn giám sát. Ghi mã nguồn và lần sửa, chênh lệch, việc chờ và hạn xử lý. Chỉ lập nháp, không ký, xác nhận nghiệm thu hoặc phê duyệt.

## Ca kiểm thử giả định

> Nhà thầu gửi yêu cầu YC-12 cho trục B. Nhật ký tư vấn GS-8 chỉ ghi trục A. Ghi gì vào phiếu?

Ghi thiếu chứng cứ trục B, dẫn YC-12 và GS-8, đề nghị trưởng đoàn kiểm lại phạm vi. Không dùng ghi chép trục A thay cho trục B.
