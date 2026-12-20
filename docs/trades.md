# Từ dữ liệu trích xuất đến hồ sơ chuyên môn

[Mở sáu ví dụ](../index.html#workflows) trên máy. Mỗi ví dụ có một câu giao việc, yêu cầu đầu vào, kết quả đã tính và tệp để tải. Hồ sơ minh họa dùng dữ liệu giả định. Các tệp DXF, BCF và Excel là bản xuất tĩnh. Trình duyệt không gửi dữ liệu đi, không tự mở Autodesk.

## Dùng với AI

1. Nói vị trí, chẳng hạn “Tôi là QS”. AI gọi `onboarding_start` rồi `onboarding_step` theo việc bạn đã nhận. Nếu chưa có hồ sơ, xin nguồn và làm thử trên bản mẫu riêng.
2. Nêu đầu việc, mã nguồn, lần sửa và phạm vi. Ví dụ “Bóc khối lượng tường từ bản trích số đo, đối soát BOQ kỳ trước”. AI dùng `work_route` để chọn công cụ. Đối chiếu số đo, đơn vị, lần sửa và quy tắc với người giao. Chỉ dùng dữ liệu được phép chia sẻ.
3. Nếu cần trích từ tài liệu đang mở, ưu tiên AutoCADBridge hoặc RevitBridge có sẵn. Khớp phiên và tài liệu trước khi đọc. Với Navisworks, dùng danh sách kết quả đã xuất hoặc bộ đọc Hub đã ghim. Chuẩn hóa đúng cấu trúc JSON trước khi tính. Tên tệp không thay thế nội dung.
4. AI gửi đối tượng đầu vào cho công cụ đã chọn. Các công cụ nhận lô nhỏ trong chế độ `read_only` hoặc `plan_and_approve`. Kết quả là dữ liệu có cấu trúc. Nếu thiếu trường hoặc vượt giới hạn, kiểm tra đặc tả trong Tra cứu. Không tự chia lô nếu việc đó làm mất quan hệ giữa các dòng.
5. Chọn một dòng tính lại độc lập. Đối chiếu các điểm dừng, ghi việc chờ, người nhận và bước sau. Chỉ lưu giao ca khi được yêu cầu. Không coi bản đề xuất là quyền sửa, ký, phát hành hoặc đóng vấn đề.

## Sáu sản phẩm

| Mã | Skill và công cụ | Kiểm tra khi bàn giao |
|---|---|---|
| A | [Shopdrawing](../skills/cad-shopdrawing/SKILL.md) · `cad_shopdrawing` | Kiểm đường bao, đoạn và tổng, tỷ lệ, lề. Mẫu DXF có hình đúng kích thước mm được dịch chuyển để dàn trang. Không dùng tọa độ mẫu để định vị công trình. |
| B | [Gói Revit](../skills/revit-model-package/SKILL.md) · `revit_model_package` | Kiểm tác động của Type dùng chung và bố trí view trên sheet. Excel ghi đề xuất và điều kiện dừng. |
| C | [Đối soát clash](../skills/clash-bcf-review/SKILL.md) · `clash_bcf_review` | So cặp phần tử và phạm vi tái kiểm. Mẫu BCF 2.1 giữ hai vấn đề ở trạng thái Open, mã phần tử nằm trong mô tả. Không có góc nhìn 3D hoặc đồng bộ CDE. |
| D | [Đo bóc tường](../skills/qs-wall-boq/SKILL.md) · `qs_wall_boq` | Đổi đơn vị, đối chiếu ngưỡng trừ lỗ theo dự án và kiểm tường chưa có mã riêng. |
| E | [Nghiệm thu](../skills/qa-inspection-dossier/SKILL.md) · `qa_inspection_dossier` | So ITP, bằng chứng, kết quả đo, NCR và điểm dừng theo lô. Cần người có thẩm quyền xem xét. |
| F | [Tiến độ](../skills/planning-lookahead/SKILL.md) · `planning_lookahead` | Kiểm ngày chốt, lịch chung và quan hệ kết thúc đến bắt đầu (FS). Đối chiếu độ trễ với dự trữ của từng việc. |

## Thử lại trên máy

Cài theo [hướng dẫn Hub](../README.md). Trong mục ví dụ, chọn D và tải đầu vào JSON vào thư mục repo. Chạy lệnh sau ở thư mục gốc để tính lại. Thay tên công cụ và tên JSON tương ứng khi đổi ví dụ.

```powershell
python -m servers.local --root .test-trades --project demo --mode read_only call qs_wall_boq "@D-qs-wall-boq.json"
```

So kết quả JSON với phần **Xem dữ liệu và kết quả**. Với hồ sơ thật, dùng bản riêng ngoài repo và thay toàn bộ số liệu mẫu. Bốn tệp Excel là ảnh chụp số liệu tại thời điểm tính. Khi đổi đầu vào cần tính lại trong Hub.

## Dành cho người đóng góp

Mỗi thư mục skill chứa `examples/case.json` gồm tên công cụ, đầu vào và kết quả mong đợi. Khai báo công cụ nằm trong `servers/trades.py` cùng các hàm `spec()` của sáu bộ xử lý. Thêm thư mục skill không cấp quyền nạp mã Python.

Sau khi thay đổi mẫu công khai, cài các thư viện trong `requirements-phase1.txt` rồi chạy theo thứ tự sau.

```powershell
python -m examples.trades.generate
python -m servers.guide
python -m unittest tests.test_trade_integration tests.test_export_dxf tests.test_export_bcf tests.test_export_xlsx
```

Bộ sinh chỉ xử lý sáu mẫu công khai định trước và ghi lại thư mục `examples/trades/samples`. Trang xác minh mã SHA-256 của dữ liệu và tệp đính kèm. Không đặt dữ liệu dự án thật vào các mẫu này.
