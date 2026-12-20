# Tổ cốt thép

Đội trưởng nhập thay vào [Sổ của đội trưởng](../../templates/vn-rebar-worker.csv). Ghi đúng ca, phạm vi, mã nguồn và lần sửa. Thiếu tài liệu thì để trống ô liên quan, ghi `CHO` và nêu người cần hỏi.

## Hồ sơ phải có

Bảng thống kê cắt uốn thép (BBS), phiếu xuất, thẻ bó, mã lô và phiếu giao theo cấu kiện.

## Cách ghi sổ

So mã thanh, phiên bản BBS và đơn vị đếm trước khi đối chiếu nhập, sử dụng, trả kho. Số đã lắp có thể thuộc số đã gia công, tránh trừ hai lần. Khi hồ sơ đã có đúng định dạng, dùng `site_transfer_reconcile` với mã dữ liệu `vn-rebar-worker` của tổ và đối chiếu báo cáo.

## Ví dụ giả định

Nhận bó B7 gồm 20 thanh, đã lắp 12 và trả kho 3. Sổ còn 5 thanh cần đối chiếu tại khu. Thiếu thẻ bó thì giữ riêng dòng này.

## Chuyển ca

Chuyển dòng còn vướng cho kỹ sư phụ trách của nhà thầu, kèm nguồn và hạn phản hồi. Không ký thay, xác nhận nghiệm thu hoặc chỉ đạo thao tác.
