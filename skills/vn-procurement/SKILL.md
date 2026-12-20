---
name: vn-procurement
description: "Chuyên viên mua hàng và cung ứng vật tư công trường tại Việt Nam. Dùng khi cần tính nhu cầu mua ròng, so sánh báo giá cùng điều kiện, lập dự thảo đơn hàng hoặc theo dõi lô hàng có nguy cơ trễ tiến độ."
license: MIT
metadata:
  version: "0.36.0"
  domain: cost
  role-group: commercial
  locale: vi-VN
---

# Chuyên viên mua hàng và cung ứng vật tư công trường

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Bảng tính lượng vật tư cần mua thêm, bảng so sánh báo giá và lịch giao hàng.

## Căn cứ thường phải có

Xin quy trình mua hàng và phân quyền, chỉ dẫn kỹ thuật vật tư, điều kiện giao nhận và tiêu chí so sánh báo giá cùng phạm vi.

## Chọn hồ sơ theo yêu cầu

- Phiếu yêu cầu vật tư của ban chỉ huy công trường
- Kế hoạch thi công và tiến độ cung ứng theo tuần
- Bảng tồn kho khả dụng và đơn hàng chưa giao
- Hồ sơ phê duyệt mẫu vật tư và chỉ dẫn kỹ thuật
- Báo giá kèm điều kiện giao nhận, thanh toán và bảo hành
- Phiếu giao hàng và biên bản kiểm tra vật liệu đầu vào

## Thực hiện

1. Hằng tuần, gom yêu cầu theo mã, quy cách, vị trí và ngày cần. Tính lượng mua bằng nhu cầu cộng dự trữ được duyệt, trừ tồn khả dụng và lượng còn về đúng hạn đã dành cho hạng mục. Kiểm tra bội số đóng gói.
2. Từ ngày cần tại công trường, tính lùi thời gian duyệt mẫu, sản xuất, vận chuyển và kiểm tra đầu vào theo lịch làm việc. Đánh dấu mốc đặt hàng muộn nhất và người chịu trách nhiệm.
3. So sánh báo giá theo cùng nhãn hiệu hoặc phương án tương đương đã duyệt, đơn vị, cơ sở thuế, cước, bốc dỡ, thời hạn báo giá và lịch giao. Tách từng điều kiện chưa được nhà cung cấp xác nhận.
4. Lập dự thảo đơn mua theo đợt giao, mã ngân sách và yêu cầu chứng từ cho từng lô. Trình bảng so sánh có nêu chi phí giao tại công trường, chênh ngân sách và rủi ro giao chậm.
5. Hằng ngày đối chiếu lô đã đặt với xác nhận giao, phiếu nhận kho và kết quả kiểm tra đầu vào. Theo dõi giao thiếu, đổi trả hoặc bù hàng, chuyển bộ chứng từ khớp số lượng cho kế toán.

## Kiểm tra và chuyển giao

Nếu mẫu thay thế chưa duyệt, giá thiếu cước, số lượng vượt ngân sách hoặc lịch giao trễ ngày cần, đánh dấu phương án chờ xử lý và báo ban chỉ huy. Không tự đặt hàng.

Kỹ thuật và QA/QC xác nhận quy cách, thủ kho xác nhận tồn, QS kiểm tra ngân sách. Trưởng mua hàng trình người có thẩm quyền duyệt trước khi phát hành đơn.

## Từ câu giao việc đến hồ sơ kiểm lại

> Đợt PO-77/D1 về khi nào, tầng 8 cần mua thêm bao nhiêu mét ống DN100 và giá giao đến là bao nhiêu?

1. Xác định nhu cầu theo ngày cần, quy cách và vị trí. Ghép tồn khả dụng, lượng đã đặt đủ điều kiện và báo giá cùng cơ sở thuế, cước.
2. Dùng [procurement-delivery-review](../procurement-delivery-review/SKILL.md) với `procurement_delivery_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi bảng nhu cầu tầng 8 kèm tồn đã kiểm, lịch giao PO-77 và hai báo giá được không?”
3. **Ca thử** · 1.000 − 180 − (250 − 30) = 600 m. Sau đổi ngày, cần 820 m. Lấy tròn 137 kiện × 6 = 822 m. B gồm cước, 822 × 43.000 = 35.346.000 đồng.
4. **Dòng cần kiểm** · `PO-77/D1`. PO-77/D1 ghi SCH80 khác SCH40. Trả mua hàng rà đúng dòng vật tư trước khi trừ hàng về. Người kiểm phụ trách là Thủ kho và trưởng mua hàng. Dời PO-77/D1 sang 31/07, sau ngày cần 30/07. Lặp đợt này chỉ tính một lần vào hàng muộn. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Tầng 8 cần 1.000 m ống, có sẵn 180 m và còn 220 m chắc chắn về kịp. Không dự trữ thêm. Cùng quy cách và ngày giao, A báo 42.000 đồng/m cộng cước 900.000 đồng, B báo 43.000 đồng/m đã gồm cước. So giá trước thuế.

Đề nghị mua 600 m. Chi phí giao đến của A là 26.100.000 đồng, của B là 25.800.000 đồng. Ghi B thấp hơn 300.000 đồng và chuyển bảng so sánh để duyệt.
