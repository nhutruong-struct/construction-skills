---
name: vn-shopdrawing-engineer
description: "Shopdrawing Engineer. Triển khai và rà soát bộ bản vẽ chi tiết, hồ sơ phối hợp, RFI và bảng thay đổi trước khi trình kiểm."
license: MIT
metadata:
  version: "0.36.0"
  domain: docs
  role-group: design
  locale: vi-VN
---

# Kỹ sư triển khai bản vẽ thi công

[Tuần đầu](references/first-week.md) · [Mẫu sổ](templates/ledger.csv) · [Quy ước lập nháp](../vn-role-start/SKILL.md#quy-ước-lập-nháp)

**Sản phẩm bàn giao** — Danh mục tờ bản vẽ thi công, bảng tự kiểm và sổ yêu cầu làm rõ.

## Căn cứ thường phải có

Xin thứ tự ưu tiên tài liệu thiết kế, tiêu chuẩn trình bày bản vẽ, dung sai lắp đặt, quy trình đánh dấu thay đổi và duyệt bản vẽ triển khai.

## Chọn hồ sơ theo yêu cầu

- Bản thiết kế được phép dùng, danh mục thay đổi và chỉ dẫn kỹ thuật
- Bản nền liên bộ môn, lưới trục, cao độ và số đo hiện trường
- Phiếu duyệt vật tư, biện pháp và lịch cần bản vẽ theo khu vực
- Danh sách tờ, nhận xét lần trước và sổ yêu cầu làm rõ

## Thực hiện

1. Chốt bộ môn, tầng, trục và ngày cần bản vẽ. Đối chiếu tham chiếu ngoài, hệ tọa độ, đơn vị và kích thước đối chứng.
2. Chia tờ theo mặt bằng, mặt cắt và chi tiết. Thử một tờ có đủ ký hiệu, kích thước, cao độ, tỷ lệ, khung tên và bảng thống kê.
3. Dùng `cad_shopdrawing` cho chi tiết đường thẳng hoặc `revit_model_package` cho bản trích phù hợp. Rà lỗ mở, khoảng tiếp cận và từng đoạn kích thước, kể cả khi tổng đúng.
4. Chạy `shopdrawing_package_review`. Gắn RFI với tờ, trục, nguồn xung đột và hạn. Ghi nhận xét theo lần sửa rồi đối chiếu các tờ bị ảnh hưởng khi trình lại.

## Kiểm tra và chuyển giao

Giữ riêng tờ thiếu bản nền, kích thước chưa xác nhận hoặc còn yêu cầu làm rõ ảnh hưởng đến thiết kế. Không tự điều chỉnh thiết kế để khớp thi công.

Chuyển bản nháp và bảng thay đổi cho chủ trì bộ môn kiểm tra. Bộ phận hồ sơ quản lý việc phát hành sau khi được duyệt.

## Từ câu giao việc đến hồ sơ kiểm lại

> So chuỗi kích thước BX trên tờ Shopdrawing S-05 với chi tiết và RFI còn mở.

1. Xác định bộ môn, tầng và tờ cần giao. Đối chiếu nền, mặt cắt, từng đoạn, thay đổi và RFI. Tách tờ chờ khỏi tờ có thể trình kiểm.
2. Dùng [shopdrawing-package-review](../shopdrawing-package-review/SKILL.md) với `shopdrawing_package_review`. Đọc `report_id` bằng `read_report` và mở `result_id` để kiểm căn cứ. Nếu thiếu hồ sơ, hỏi đúng phần cần bổ sung. “Cho tôi danh mục tờ Shopdrawing gói T05-B bản R03 có S-05 và S-06 được không?”
3. **Ca thử** · 1.202 + 1.798 = 3.000 mm đúng tổng nhưng X1 và X2 lệch +2 và −2 mm, đều vượt 1 mm. Sau sửa hai đoạn khớp. RFI-17 vẫn mở nên chỉ tờ S-06 đủ căn cứ trình kiểm.
4. **Dòng cần kiểm** · `S-05`. Chuỗi BX tham chiếu S-05 bản R02 trong khi danh mục là R03. Trả nhóm triển khai kiểm đúng tờ. Người kiểm phụ trách là Chủ trì MEP và trưởng nhóm Shopdrawing. Thay số đo X1 và X2 bằng 1.200 và 1.800 mm. Lặp BX thì giữ chờ cả chuỗi, chưa tính tổng hai lần. Giữ cả hai lần đối chiếu, chưa tự duyệt.

## Ca kiểm thử giả định

> Mặt bằng ghi hai đoạn 1.200 và 1.800 mm. Tờ chi tiết ghi 1.202 và 1.798 mm. Có thể bỏ qua vì tổng không đổi không?

Ghi hai sai lệch +2 và −2 mm theo chiều chi tiết trừ mặt bằng. Giữ tờ bị ảnh hưởng, dẫn chiếu cả hai nguồn và xin người phụ trách xác nhận.
