# R32 và R33 · Đối chiếu vòng bổ sung và phiếu ca trước

[Mẫu ngoại tuyến](../examples/workbench/permit_operations.py) · [Bài kiểm](../tests/test_permit_operations.py) · [Hồ sơ giấy phép](roles-management-plan.md#audit-32) · [Vận hành](roles-management-plan.md#audit-33)

Các mẫu dùng khu B, ngày chốt 31/07/2026. `source_id` dẫn tới bản kê các bảng được phép đọc trong dự án. Mỗi dòng có `id` riêng trong bảng. Giữ số chứng từ và vị trí nguồn ở `source` hoặc `ref`. Ngày theo dạng `YYYY-MM-DD`. Xem `links` để truy lại từng dòng.

## R32 · Biên nhận theo mã yêu cầu

Trong bài thử, mỗi lần gửi riêng phải có biên nhận trỏ đúng mã phản hồi. Nhập lại cùng phiếu không phát sinh lần gửi. Khi có nhiều lượt gửi khác nhau trong cùng một vòng, xem từng cặp trong `response_history`. Một phiếu đến trước không khép lượt gửi sau. Khi còn thiếu, giữ riêng vòng đó và trả đúng mã cần bổ sung. Quy ước này dùng cho đối chiếu bản trích, chưa xác định nghĩa vụ pháp lý.

Gọi `permit_dossier_review` với hồ sơ `review-r32-v1`. Các căn cứ và thời điểm có hiệu lực do người phụ trách cung cấp và xác minh. Mẫu chỉ đối chiếu chứng từ, không suy thời hạn, nộp hồ sơ hoặc kết luận pháp lý.

| Bảng | Khóa và chứng cứ |
|---|---|
| `basis` | Danh mục theo hồ sơ, địa điểm, khối, lần sửa, nguồn, người và ngày kiểm, khoảng hiệu lực đã xác nhận |
| `requests` | Mã yêu cầu, ngày, vòng, chỉ tiêu trên đơn, phương pháp, diện tích m², tờ và lần sửa, mã danh mục và phiên bản |
| `sheets` | Dòng chỉ tiêu của tờ, ngày phát hành, mã yêu cầu, mã gói, lần sửa và phiên bản tệp liên quan |
| `responses` | Phản hồi theo cùng khóa, ngày gửi và kênh `permit` |
| `receipts` | Mã biên nhận, mã phản hồi, vòng, đúng tờ và phiên bản, ngày nhận, xác nhận cùng kênh |

Ở vòng một, PH-01 đã có BN-01 cho KT-01 R03. Vòng hai dùng KT-01 R04 liên quan P01 R2 V02. Cả đơn và bản vẽ ghi 4.820 m². Chênh bằng 0, vẫn còn một vòng chờ nếu thiếu biên nhận PH-02. Phản hồi muộn hoặc bản sao biên nhận của vòng một chỉ gắn với YC-01. Biên nhận giao BIM không thay biên nhận giấy phép. Khi có BN-02B ngày 26/07 dẫn đúng PH-02, cả hai vòng có chứng từ khớp.

Đọc `data.rounds` theo mã yêu cầu và số vòng. `summary.received` đếm vòng có biên nhận hợp lệ. `summary.pending` gồm cả vòng đã nhận nhưng diện tích còn chênh. Chuyển `data.questions` cho người phụ trách hồ sơ, pháp chế và chủ trì kiến trúc. Cần tách chứng từ chưa có mã yêu cầu trước khi đối chiếu.

## R33 · Theo dõi tồn và biến động trong kỳ

Gọi `fm_workorder_review` với hồ sơ `review-r33-v1`.

- `period` khai một kỳ có ngày chốt nằm trong kỳ. `orders` ghi mã phiếu, ngày mở, hạn, người nhận, lần sửa và phòng lúc mở. Mỗi `source` định danh một dòng phiếu riêng. `opening` ghi các phiếu đang mở tại cuối ngày liền trước kỳ, cùng hạn và lần sửa.
- `assets` là danh mục bàn giao. `register` là sổ vận hành từ nguồn độc lập. Ghép theo mã, sê-ri, tầng, hệ, phòng, gói, lần sửa và phiên bản tệp. `moves` nhận tối đa một lần chuyển phòng đã xác nhận cho mỗi thiết bị trong phạm vi bản trích. Dùng phòng mới từ ngày chuyển. Khi lịch sử phức tạp hơn, giữ phiếu chờ người kiểm.
- `events` ghi biến động từ đầu kỳ theo `seq` liên tiếp từ 1, ngày và trạng thái `completed` hoặc `reopened`. Từng lần đóng phải có một dòng `evidence` đúng mã biến động, phiếu, vị trí tại ngày làm, lần sửa, đơn vị, ngày kiểm và người kiểm. Mở lại thì lần đóng trước vẫn nằm trong lịch sử, cần bằng chứng riêng cho lần đóng tiếp.
- Phiếu `day` chỉ ghi `due_on`. Phiếu `h` có ngưỡng `due_hours`, số đọc tại ngày chốt trong `readings` và số giờ khi hoàn tất trong chứng từ đóng. Số giờ phải cùng thiết bị và không giảm. Mẫu không xử lý đổi đồng hồ.

Trong `data.period_report`, 11 phiếu đến hạn tháng 7 gồm 9 đúng hạn, 1 hoàn tất trễ và WO-11 còn mở. Tỷ lệ đúng hạn là 9/11 = 81,82%. WO-12 có hạn 25/06 ghi ở `data.carryover`, cùng WO-11 trong `data.shift_handover`. Phiếu giờ máy có bảng `data.hourly` riêng. Nếu chứng từ trong kỳ chưa đủ thì tỷ lệ để trống.

EQ-01 SN01 tầng L1 chuyển P101 sang P201 ngày 21/07. Nếu sổ còn V02 trong khi P01 R2 đã sang V03, WO-12 ở trạng thái `hold` trong sổ chuyển ca để kiểm lại, phòng sử dụng để trống. Khi sổ khớp P201 và có BB-12 ngày 24/07, chỉ còn WO-11 của EQ-02 SN02 tầng L2 phòng P102. Tỷ lệ vẫn 81,82%. Đối chiếu cả lịch sử trong `data.register` với trưởng kỹ thuật và giao sổ tồn cho trưởng ca. Không tự đóng việc hoặc điều khiển thiết bị.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_permit_operations
```
