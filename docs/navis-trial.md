# Đối chiếu kết quả kiểm tra va chạm đã lưu trong Navisworks và lập nháp BCF 2.1

**v0.14.0 · Bộ thử ngoại tuyến.** Các mã phiên, mô hình và vấn đề trong bộ này đều giả định. Ba ca dùng hai mô hình và hai phép kiểm trùng tên. Chọn phép kiểm có GUID kết thúc bằng 00a, giữ nguyên thời điểm chạy. Một nhóm chứa bốn kết quả riêng lẻ trên hai trang. Dòng đầu tiên sau tóm tắt bị chia giữa hai trang. Đơn vị hiển thị là mm, số đo gốc dùng m, số âm biểu thị xuyên khối.

## Đọc ba cặp JSON

| Cặp đầu vào và kết quả | Điều cần thấy |
|---|---|
| `navis-match` | Đối chiếu đủ bốn mã, cặp đối tượng, trạng thái và khoảng cách. Hai dòng đảo chiều −8 và −12 mm gộp vào bản nháp cập nhật vấn đề I-1. Khe hở 25 mm cần lập vấn đề mới ở trạng thái nháp. Khe hở 50 mm đạt yêu cầu. I-2 vẫn chờ kiểm vì bản trích chưa chứng minh đủ phạm vi. |
| `navis-drift` | Cùng số dòng nhưng thiếu 01e và thừa 01a so với bảng kiểm. Mã 01b lệch trạng thái và dấu khoảng cách. Có bốn cảnh báo, không lập nháp. |
| `navis-held` | Hai bên khớp cả Approved và Resolved. Dừng lập nháp để người phụ trách rà lại sổ vấn đề. Không tự đóng. |

Đọc tệp có đuôi `-input.json` rồi so với `-output.json`. `matched` cho biết dữ liệu hai bên khớp. `reviewable` cho biết có thể lập nháp theo quy tắc. `review` để trống khi bị chặn. Cả hai cờ đều không cấp quyền chạy lại clash hay phê duyệt.

## Phát lại trong thư mục mã nguồn

Chạy với Python của repo. Lệnh đầu kiểm ba ca và mở lại BCF mẫu bằng thư viện chuẩn. Lệnh thứ hai dùng thêm bcf-client nếu đã cài. Đổi đường dẫn tệp nếu bộ thử đã giải nén ở thư mục khác.

```powershell
python -m examples.field.navis_trial
python -m examples.field.navis_trial --check-client --receive navis-match.bcfzip
python -m servers.local --mode read_only call navis_reconcile_saved "@navis-match-input.json"
```

`navis-receipt.json` ghi SHA-256 của BCF và nội dung đọc lại bằng thư viện chuẩn. Hai chủ đề phải là Open, gồm một cập nhật và một tạo mới. Kiểm GUID chủ đề, nhãn action, issue_id nếu có, ba nhãn result_id, tiêu đề, mô tả và ưu tiên. BCF mẫu chỉ kèm văn bản và nhãn. Mã InstanceGuid của Navisworks không thay thế được GlobalId của IFC để tạo góc nhìn. Bộ đọc giới hạn đúng cấu trúc ZIP_STORED của mẫu DEMO, tối đa 1 MiB. Biên nhận này chưa xác nhận ứng dụng bên nhận đã nhập thành công.

## Còn chờ thử trực tiếp

1. Trên máy có Manage tương thích và NWF thử được giao, ghi phiên bản, PID, tài liệu, lần sửa và phép kiểm. Dùng quyền chỉ đọc. So tập mô hình, tập chọn, quy tắc loại trừ, thời điểm chạy và trạng thái với Clash Detective.
2. Lập bảng kiểm độc lập, đo kiểm đơn vị và chiều dấu. Thu ba báo cáo, kiểm hết các trang và từng kết quả con. Nếu trạng thái hoặc lần chạy đổi, dừng và đối chiếu lại. Không chạy lại, lưu hay sửa tệp theo quyền đọc.
3. Mở bản sao BCF mẫu trong ứng dụng nhận ở không gian thử riêng. Ghi tên và phiên bản ứng dụng, mã băm gói, số chủ đề, GUID, nhãn, dấu tiếng Việt và mọi trường mất khi nhập. Chỉ đánh dấu đạt khi so được với biên nhận. Không gửi lên CDE.
