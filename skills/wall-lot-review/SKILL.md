---
name: wall-lot-review
description: Đối chiếu công tác xây tường (4D/5D) giữa QS, QA/QC và tiến độ tại cùng ngày chốt. Dùng khi có bản trích khối lượng, hồ sơ ITP, lịch công việc và bảng đơn giá VND để kiểm liên kết tường với WBS và BOQ. Với bản trích Revit, kiểm tường đặc hoặc tường có cửa đi, lỗ mở chữ nhật, đối chiếu số đo thực với khối lượng được khấu trừ theo BOQ. Nếu chỉ đo bóc tường, dùng qs-wall-boq.
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
---

# Đối chiếu công tác xây tường

Bắt đầu bằng mã khu vực cần nghiệm thu và ngày chốt. Nếu thiếu, hỏi người giao “Mình đang đối chiếu khu vực nào, đến hết ngày nào?”. Nếu cần luyện tập, dùng [tình huống mẫu](examples/case.json) tách biệt hồ sơ thực tế.

## Giới hạn và cách chia lô

`wall_lot_review` nhận tối đa 64 dòng tường (`qs.walls`) và 32 dòng ô mở mỗi tường (`openings`). Hai lệnh Revit nhận tối đa 64 bản trích (`snapshots`), một tường thẳng đứng, trục thẳng nằm ngang trên mỗi dòng. Dùng `revit_wall_lot_review` cho tường đặc. Với `revit_opening_lot_review`, chỉ nhận cửa đi và lỗ mở chữ nhật xuyên tường, tối đa 256 ô cắt (`inserts`) cả lô. Đầu vào mỗi lệnh tối đa 256 KiB.

Chia theo tầng hoặc khu vực có hồ sơ nghiệm thu riêng, giữ tường và toàn bộ ô cắt cùng lượt. Khi gộp cùng lần sửa và ngày chốt, kiểm đủ bốn nguồn, rà trùng mã tường và mã ô. Cộng riêng khối lượng cùng đơn vị theo BOQ, giữ danh sách thiếu giá và chỉ tính một lần độ trễ của mỗi công việc.

## Nhận bàn giao

- Lấy bốn bản trích đã được phép sử dụng. Trong `records`, mỗi bộ môn có một dòng ghi mã tài liệu, lần sửa đổi, phạm vi nghiệm thu và ngày chốt. Giữ nguyên lần sửa riêng của từng nguồn. Đối chiếu với hồ sơ gốc để kiểm tra phạm vi áp dụng và ngày hiệu lực của bảng số đo và bảng đơn giá. Công cụ chỉ có khai báo cho hai nguồn này.
- QS cung cấp đầu vào `qs_wall_boq` gồm số đo, quy tắc khấu trừ lỗ mở, mã BOQ và đơn vị. Chỉ dùng chung một dòng nếu tất cả tường gộp cùng công việc và cùng điều kiện đo. Dùng `boq=null` nếu chưa xác định mã.
- QA/QC cung cấp đầu vào `qa_inspection_dossier` kèm phiếu yêu cầu nghiệm thu đúng phạm vi. Giữ nguyên kết quả, điểm dừng và hồ sơ không phù hợp (NCR). Thiếu phiếu yêu cầu thì xin lại trước khi ghép.
- Kỹ sư tiến độ cung cấp đầu vào `planning_lookahead` có lịch làm việc và kế hoạch gốc. Trong `links`, mỗi `wall_id` gắn tối đa một công việc và đúng mã WBS của việc đó. Bỏ dòng liên kết còn thiếu để nhận cảnh báo. Không suy ra quan hệ từ tên.
- Đối chiếu `prices.items` theo cặp mã BOQ và đơn vị m2 hoặc m3. Đơn giá VND là chuỗi số nguyên dương. Khi thiếu giá, giữ dòng ngoài bảng giá và yêu cầu xác nhận.

## Khi có bản trích Revit

Ưu tiên `revit_wall_lot_review` cho tường đặc thẳng, đứng, tiết diện chữ nhật. Nếu cần đọc trên ứng dụng đang mở, ghim đúng phiên và tài liệu qua RevitBridge. Xác nhận không có lỗ mở, liên kết và lần sửa trước khi nhận số liệu. Giữ riêng `snapshots` theo hợp đồng revit_check_wall, `measurements` có Area và Volume gốc, `bindings` có mã đọc lại và `lot` là bốn đầu vào cùng bảng liên kết. Mỗi ID chỉ xuất hiện một lần trong từng tập. Mỗi dòng QS ứng với một tường. Không suy Area và Volume gốc từ kích thước hoặc dùng số làm tròn trên màn hình.

Mã `schedule_code` có dạng `01.02|XAY-02` và `boq_code` có dạng `TUONG.200|m3`. Lấy từ tham số được dự án xác nhận. Nếu sai nguồn, chưa có số đo độc lập hoặc thiếu mã, dừng yêu cầu kiểm Revit để làm rõ. Không dùng kết quả của quy trình khác để xác nhận đã kiểm mô hình.

## Tường có cửa đi hoặc lỗ mở

Chọn `revit_opening_lot_review` khi lô Revit có ít nhất một cửa đi hoặc lỗ mở chữ nhật xuyên qua tường. Giữ nguyên các bản trích tường và số đo Area, Volume gốc. Kiểm trục ngang ở chân tường, bề dày, mã chủ và từng vị trí cắt. Trong `hosts`, ghi danh sách ID cửa và ID lỗ của từng tường theo mô hình. Trong `inserts`, khai kích thước ô cắt thật cùng tọa độ góc dưới trái theo mm nguyên. Không lấy kích thước danh nghĩa của cánh hoặc khuôn cửa làm kích thước ô. Dừng để làm rõ nếu có ô bất quy tắc, hướng trục không rõ, thiếu tọa độ hoặc không xác định được phần tử chủ.

So khối lượng vật lý sau khi trừ tất cả ô với số đọc Revit. Tính riêng BOQ theo quy tắc dự án đã giao. `above` không trừ ô bằng ngưỡng, `at_least` có trừ. Báo ID các ô đã trừ và chênh lệch trong `reconciliation` cho từng tường. Nếu chưa có quy tắc, hỏi người phụ trách. Khi làm mẫu có thể so sánh nhiều giả định, ghi rõ điều kiện từng bảng.

## Kiểm tra và bàn giao

Với lô thông thường không yêu cầu xác minh Revit, gọi `wall_lot_review` với bốn **đầu vào gốc**, bảng nguồn và liên kết. Nếu lô, ngày chốt, mã chứng từ hoặc lần sửa mâu thuẫn, dừng ghép và xin nguồn đã hiệu chỉnh. Không sửa các khai báo chỉ để vượt kiểm tra.

Kiểm lại một dòng bằng khối lượng thuần nhân đơn giá. Khối lượng đã nhân số lượng tường. Làm tròn từng dòng đến đồng, từ nửa đồng làm tròn lên, rồi cộng. `cost.total_vnd=null` nghĩa là chưa đủ căn cứ tính toàn lô. `subtotal_vnd` chỉ gồm các dòng có giá. Số ngày trễ là ngày làm việc so với mốc gốc của công việc, chỉ đếm một lần khi nhiều tường cùng việc.

Báo mã lô, ngày chốt, phần đã có giá, phần còn thiếu và việc cần xử lý theo `actions.owner`. Phân biệt `cost.complete` với tình trạng hồ sơ. `ready_for_review` chỉ là đủ dữ liệu để trình người kiểm. Không ký, đóng NCR, ra lệnh thi công hay đề nghị thanh toán tự động.
