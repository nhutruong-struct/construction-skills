---
name: clash-bcf-review
description: "Rà kết quả va chạm đã trích từ Navisworks hoặc IFC. Đối chiếu dung sai giao khối, khoảng hở, cặp phần tử đảo chiều và sổ vấn đề kỳ trước để lập nháp BCF cho điều phối viên BIM."
license: MIT
metadata:
  version: "0.36.0"
  domain: coordination
  locale: vi-VN
---

# Rà va chạm và lập nháp BCF

BCF là định dạng trao đổi vấn đề trong phối hợp BIM. Mỗi vấn đề cần truy ngược được về cặp phần tử và lần kiểm. Bắt đầu bằng việc đối chiếu báo cáo được phép dùng với ma trận kiểm va chạm và sổ vấn đề còn mở.

## Chuẩn bị một lô

1. Ghi mã nguồn `source`, lần sửa `revision` và mã phạm vi `scope`. Dùng mã ngắn tối đa 64 ký tự, bắt đầu bằng chữ hoặc số ASCII, có thể thêm dấu chấm, gạch nối và gạch dưới. Giữ cùng mã phạm vi qua các lần sửa khi mô hình liên kết, hai tập chọn, vùng kiểm, quy tắc bỏ qua và ngưỡng vẫn tương ứng. Đổi mã nếu phạm vi hoặc quy tắc thay đổi.
2. Chọn một nguồn định danh cho cả lô, kể cả sổ cũ. Với `origin=navisworks`, lấy các dòng kết quả riêng lẻ từ Clash Detective, bỏ dòng tổng và nhóm. Dùng `result_id` để tra kết quả, lấy hai InstanceGuid `item_a`, `item_b` dạng 8-4-4-4-12 cho `a`, `b`. Với `origin=ifc`, lấy trực tiếp hai GlobalId dài 22 ký tự, giữ nguyên hoa thường. Nếu báo cáo IFC thiếu mã dòng, dùng mã tham chiếu ổn định của dòng trong bản trích. Dừng để xác minh khi mã phần tử thiếu, trùng giữa các mô hình hoặc thay đổi mà chưa có đối chiếu.
3. Kiểm tra đơn vị và quy ước dấu trước khi lập `clashes`. Ghi `signed_distance_mm` âm cho độ xuyên, bằng 0 khi tiếp xúc, dương cho khe hở. Nếu báo cáo IFC ghi độ xuyên 12 mm dưới dạng độ lớn, nhập `-12`. Không suy đơn vị từ `distance_raw` của Navisworks. Điền mã tầng `storey` và mã hệ thống `system` thống nhất cho cả hai chiều, chẳng hạn `T02` và `KC+DHKK` cho kết cấu và điều hòa không khí. Mỗi nhãn tối đa 48 ký tự. Không nhập đường dẫn hoặc lệnh.
4. Trong `previous_issues`, ghi từng `issue_id` đang mở cùng `scope` cũ và cặp `a`, `b`. Chỉ đặt `rechecked=true` khi có bằng chứng cả hai phần tử đã được kiểm lại theo cùng quy tắc. Nếu nhiều issue cùng phạm vi gắn một cặp, đối chiếu sổ trước khi chạy. Chỉ dùng danh sách rỗng khi đã xác minh không có vấn đề cũ liên quan.
5. Đặt `scope_complete=true` khi đã xác minh đúng lần chạy, đủ liên kết, tọa độ, hai tập chọn và toàn bộ kết quả. Đặt `false` khi thiếu mô hình, báo cáo cũ, bị cắt trang, thiếu hình học hoặc chưa xác minh phạm vi. Mỗi lô tối đa 100 kết quả và 100 vấn đề cũ. Khi cần chia, giữ các dòng cùng cặp trong một lô và đánh dấu phạm vi thiếu nếu chỉ có một phần báo cáo.

### Mã ghép từ IFC

Khi `bim_detect_clashes` trả nhiều tầng hoặc hệ trong một nhãn, tra bảng mã dự án trước khi điền `storey` và `system`. Ví dụ, đối chiếu `L1/L2` với `L1+L2` và `MEP/PIP` với `MEP+PIP`. Giữ nhãn gốc và mã đã quy đổi cùng `result_id` trong bảng đối chiếu. Công cụ không nhận dấu `/` trong nhãn. Nếu hai nhãn khác nhau cùng quy về một mã hoặc chưa rõ ý nghĩa dấu phân cách, dừng để điều phối viên xác minh.

## Phân loại và đối chiếu

Gọi `clash_bcf_review` theo [ca giả định](examples/case.json). Hai ngưỡng phải lấy từ ma trận dự án và nhập rõ theo mm, từ 0 tới 1 000 000. Chỉ dùng `clearance_mm=0` khi phạm vi không kiểm khoảng hở.

| Số đo | Kết quả |
|---|---|
| Độ xuyên lớn hơn `hard_tolerance_mm` | `hard` · giao khối, đề xuất ưu tiên cao |
| Khe hở từ 0 đến dưới `clearance_mm` | `clearance` · thiếu khoảng hở, đề xuất ưu tiên thường |
| Độ xuyên dương trong dung sai hoặc khe hở đạt ngưỡng | `within_tolerance` · giữ bằng chứng, không lập nháp |

Đọc `summary` và `groups` theo tầng và hệ thống. A–B và B–A tính một lần. Ưu tiên độ xuyên vượt dung sai lớn nhất, sau đó đến khe hở thiếu nhiều nhất. Dòng đại diện đứng đầu `result_ids` và quyết định nhóm. Kiểm lại các mã còn lại để tránh bỏ sót vị trí khác trên cùng cặp.

## Bàn giao và kiểm chứng

- Đối chiếu tổng dòng với số trùng cộng số cặp giao khối, thiếu khoảng hở và trong dung sai. Trong ví dụ, bốn dòng cho ba cặp. C02 đảo chiều C01 và xuyên sâu hơn. Đề xuất cập nhật BCF-17, tạo mới cho C03 và rà lại BCF-18 ở đúng ngưỡng 50 mm. BCF-19 chưa có bằng chứng kiểm lại.
- Mỗi mục `draft_topics` có đề xuất `create` hoặc `update`, tiêu đề, mô tả, ưu tiên, mã dòng và cặp phần tử. Đối chiếu `issue_id` với chủ đề cũ khi cập nhật. Giao điều phối viên đối chiếu mức ưu tiên, bổ sung góc nhìn, đầu mối và hạn xử lý trước khi lập gói BCF 2.1. Chỉ dùng `ifc_guids` đã kiểm chứng để liên kết thành phần IFC. Giữ `navis_ids` làm tham chiếu Navisworks, tuyệt đối không tự tạo GlobalId.
- Rà `follow_up` riêng. Giữ `not_checked` nếu khác phạm vi, thiếu dữ liệu hoặc chưa kiểm lại cặp. Chỉ trình `close_candidate` cho người có thẩm quyền sau khi so bằng chứng với mô hình mới. Nếu thiếu tệp ống và báo cáo trống, giữ toàn bộ issue liên quan để kiểm lại.

Công cụ chỉ phân tích số đo đã cung cấp. Công cụ không chạy kiểm hình học, tạo tệp BCF, tự đóng vấn đề, sửa mô hình hay ghi lên môi trường dữ liệu chung (CDE).

## R30 · Theo vấn đề phối hợp khi đối tượng đổi GUID

Với `clash_bcf_review`, dùng `source_id` trỏ bản kê `review-r30-v1` của `vn-bim-coordinator`. Kiểm quyền đọc, dự án, phạm vi và lần sửa của từng bảng. Nhận hai bản trích vấn đề, cặp bộ môn, tầng, mã lần kiểm, GUID, vị trí mm và bảng đổi mã có xác nhận. Chỉ nối sau khi `bim_federation_preflight` xác nhận phạm vi có thể so. Giữ mã chủ đề BCF.

Bộ nguồn mẫu gồm `previous`, `current`, `aliases`, `receipts`.

8 vấn đề gồm 5 giữ GUID, 2 có ánh xạ một đối một và 1 tách thành hai đối tượng. Nối được 7, giữ 1 chờ. Đảo thứ tự cặp không tăng số lượng. Thiếu lượt kiểm mới không tự đóng vấn đề cũ.

Giao bảng kế thừa chủ đề và danh sách phải kiểm lại cho điều phối BIM cùng hai chủ trì bộ môn. Chưa chạy lại clash hay gửi BCF ra ngoài. Đọc `evidence_rows` để tìm mã và vị trí từng dòng đã dùng. Nếu có hồ sơ bị trả, giữ bản cũ để người nhận kiểm tra lại.
