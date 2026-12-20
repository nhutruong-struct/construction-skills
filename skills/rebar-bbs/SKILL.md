---
name: rebar-bbs
description: "Dùng khi QS, BIM hoặc kỹ sư cần bóc riêng cốt thép, lập Bar Bending Schedule (BBS) từ Revit, kiểm thép đai và móc, đối chiếu nối chồng, thay đổi giữa các bản đối chiếu tồn kho, chi phí thép hoặc dự kiến cắt cây. Dùng cho dữ liệu đã đo. Không thiết kế cốt thép."
license: MIT
metadata:
  version: "0.36.0"
  domain: qto
  locale: vi-VN
---

# Thống kê cốt thép theo Mark

## Giới hạn và cách chia lô

`revit_bbs_review` nhận tối đa 64 dòng thanh (`bars`), 64 dòng mốc (`baseline`), 32 đoạn đường tim mỗi dòng (`segments`) và 128 cặp nối (`laps`). Cả lô tối đa 256 thanh thực. Chỉ dùng thanh phẳng và bộ đồng đều đủ vị trí.

Chia theo tầng hoặc cấu kiện, giữ nguyên bộ và cặp nối trong một lô. Khi gộp cùng tài liệu và lần sửa, so danh sách Mark với bản trích, giữ riêng mã trùng để kiểm. Cộng số thanh và kg theo mác, đường kính sau khi đối chiếu. Không suy phương án cắt tối ưu toàn bộ từ các lượt riêng hoặc cấp cùng cây tồn cho nhiều lượt.

## Trình tự kiểm

1. Hỏi bản nào là mốc, bản nào đang kiểm và phạm vi tầng, cấu kiện, bộ lọc. Dùng bản trích khi có sẵn. Với Revit đang mở, chỉ đọc sau khi xác minh PID, tài liệu và lần sửa qua RevitBridge. Dừng nếu quyền truy cập hoặc nguồn chưa rõ. Chuyển yêu cầu tính bê tông và ván khuôn sang quy trình bóc khối lượng kết cấu.
2. Trích một dòng cho mỗi Mark duy nhất của một Rebar đơn hoặc một bộ cùng hình, cùng kích thước. Xác nhận ID, Type, mã hình, chủ, tầng tham chiếu, vai trò, mác, đường kính danh nghĩa, số lượng thực và vị trí từng thanh. Khi nhiều Rebar trùng Mark, xin khóa đối chiếu ổn định trước khi tiếp tục.
3. Thu đường tim thật gồm cung và móc. Với từng đoạn thẳng hoặc cung tròn, lấy hai đầu, điểm giữa theo tham số chuẩn hóa và chiều dài đo theo mm. Kiểm bộ đồng đều, đủ vị trí, cùng hệ tọa độ. Ghi tổng chiều dài Revit và bước làm tròn từng thanh. Dừng khi thiếu đường tim, có thanh biến thiên, đa mặt phẳng hoặc cách làm tròn không hỗ trợ.
4. Gọi `revit_bbs_review` với chiều dài cây và hao mỗi nhát theo giả định đã nêu. Với mỗi cặp nối hai thanh thẳng đơn, khai hai Mark, chiều chồng dọc `overlap_mm` và giới hạn khoảng cách giữa hai tim thanh `max_center_distance_mm` do người thiết kế cung cấp. Thiếu giới hạn thì hỏi lại, không suy từ hình học hoặc lấy giá trị của mẫu. Đối chiếu `reconciliation` trước khi so số lượng. Móc, uốn và phần chồng đã có trong chiều dài đường tim. Cộng lại sẽ làm tăng sai khối lượng.
5. So `rows` bản mốc và bản mới cùng phạm vi theo Mark. Nếu mã thanh, mã cấu kiện hay mã tầng đã đổi, cần bảng nối trước khi kết luận. Nêu mã mới, bỏ, đổi, chênh số thanh và kg. Tách làm tròn chiều dài Revit, làm tròn khối lượng từng Mark và làm tròn lên mm cho phương án cắt.
6. Chỉ gộp cây cùng mác và đường kính, tính riêng đường cắt và đoạn dư. Không tự coi đoạn dư là tồn kho. Khi `optimal=false`, chỉ báo phương án khả thi. Bàn giao bản nháp cho QS kiểm cùng bản vẽ. Không phê duyệt, không điều khiển máy cắt, không tự chọn cấu tạo hay chiều dài neo, nối.

7. Khi cần dự trù mua mới, dùng `bbs_stock_review` với bản trích BBS, sổ kho, ngày chốt, nguồn giá và phí cắt. Tách lô theo trạng thái, mác, đường kính và chiều dài. Đối chiếu từng Mark, lượng dùng dự kiến, phần còn nguyên và phần dư sau cắt. Ưu tiên ít cây mới rồi ít mm đầu vào. Thiếu đơn giá cây cần mua thì giữ trống tổng tiền. Nếu chưa chứng minh tối ưu, nêu rõ giới hạn tìm kiếm. Không cập nhật sổ kho hoặc lập đơn mua hàng.

Nếu có `issues`, giữ việc mở và xin đối chiếu. Ghi cả hai mã thanh, ID theo từng bản, đơn vị, người kiểm, hạn và kết quả kiểm lại vào sổ sai lệch. Chỉ mở lời giải bài tập sau khi người học đã thử.

[Ca kiểm BBS](examples/case.json) dùng hồ sơ thử, số liệu đường tim từ Revit và phương án cắt giả định.
