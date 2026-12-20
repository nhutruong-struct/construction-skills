# Tổ vận hành máy

Đội trưởng nhập thay vào [Sổ của đội trưởng](../../templates/vn-equipment-operator.csv). Ghi đúng ca, phạm vi, mã nguồn và lần sửa. Thiếu tài liệu thì để trống ô liên quan, ghi `CHO` và nêu người cần hỏi.

## Hồ sơ phải có

Nhật trình theo mã máy, phiếu chuyến, phân công ca và ghi nhận bàn giao của đơn vị quản lý máy.

## Cách ghi sổ

Đối chiếu các khoảng làm việc, chờ và bảo trì với thời lượng ca. Ghi sản lượng theo đúng đơn vị phiếu, không quy đổi chuyến thành thể tích khi thiếu nguồn. Khi hồ sơ đã có đúng định dạng, dùng `equipment_shift_review` với mã dữ liệu `vn-equipment-operator` của tổ và đối chiếu báo cáo.

## Ví dụ giả định

Ca 8 giờ có 5 giờ làm việc và 2 giờ chờ. Còn 1 giờ chưa phân loại, chuyển đầu mối quản lý máy làm rõ.

## Chuyển ca

Chuyển dòng còn vướng cho kỹ sư phụ trách của nhà thầu, kèm nguồn và hạn phản hồi. Không ký thay, xác nhận nghiệm thu hoặc chỉ đạo thao tác.
