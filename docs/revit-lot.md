# Thử nghiệm đối chiếu 4D/5D cho tường không có lỗ mở qua RevitBridge

Ngày 18/12/2026, phiên điều phối kết nối Revit 2024.3 qua rvt-mcp 2.5.2 trên mô hình thử riêng. Trong cùng một giao dịch, nhóm thử tạo hai tường, gắn mã, trích xuất dữ liệu rồi hoàn tác. Chọn [RevitBridge trên trang](../index.html#lot) để tải bảng Excel, bản trích, yêu cầu MCP và kết quả.

## Kết quả đo bóc và tính chi phí

| ID tạm | Dài × cao × dày (mm) | Area (m²) | Volume (m³) | WBS và công việc | BOQ | Tạm tính |
|---|---|---:|---:|---|---|---:|
| 301589 | 5.200 × 3.000 × 138,5 | 15,6 | 2,1606 | 01.01 · VACH-01 | VACH.1385 | 3.900.000 đ |
| 301590 | 4.200 × 3.200 × 200 | 13,44 | 2,688 | 01.02 · XAY-02 | TUONG.200 | 4.032.000 đ |

Revit cung cấp kích thước, chiều dày theo loại tường, diện tích, thể tích, số phần tử chèn và các mã lấy từ thuộc tính Revit. Mã gắn vào hai tường là mã thử. Trong giao dịch, Mark chứa WBS và mã công việc, Comments chứa mã BOQ và đơn vị. Quy ước này chỉ áp dụng cho bài thử. Trên dự án, dùng ánh xạ tham số được người phụ trách xác nhận. Không ghi đè Mark hoặc Comments của phần tử hiện hữu.

Hub ghép dữ liệu với [hồ sơ mẫu công tác xây tường](wall-lot.md) chốt ngày 30/07/2026, khác ngày thử. Giá minh họa 250.000 đ/m² cho vách và 1.500.000 đ/m³ cho tường. Tổng 7.932.000 đ là tạm tính. XAY-02 dự kiến hoàn thành ngày 04/08/2026, trễ hai ngày làm việc. Cần bổ sung chứng từ XN-04 bản B, việc kiểm tra lại sau khắc phục NCR-08, kiểm tra điểm dừng M2 và xác minh tình trạng chậm tiến độ. Chưa đồng bộ lịch, đơn giá hoặc hồ sơ với hệ thống dự án.

## Kiểm chứng trên máy

1. Kiểm tra tệp chạy và add-in theo đường dẫn Codex thực dùng. Ghim đúng tiến trình theo PID sau khi kiểm tra giờ khởi động và mã tài liệu, kiểm lại view 356 và tầng 355. Chỉ thử trên mô hình trống dành riêng cho bài kiểm tra.
2. `revit_get_type_parameters` cho Width ở đơn vị chuẩn mm. Lấy giá trị 138,5 từ `canonicalValue`, tránh lấy số 139 đã làm tròn trên giao diện.
3. Dùng `revit_send_code_to_revit` trong phiên thử. Sau khi dựng hai tường độc lập, gọi Regenerate rồi đọc trục tường, hộp giới hạn và hai trường mã, Area và Volume do Revit tính và số phần tử chèn. Chỉ dùng tường thẳng, đứng, đặc, tiết diện chữ nhật đã được xác nhận. Không suy tính chất này chỉ từ số phần tử chèn.
4. Hoàn tác trong khối finally. Gateway ghi `execution=completed` và `outcome=unknown` vì không tự kiểm chứng tác động của mã động. Sau khi hoàn tác, truy vấn độc lập bằng `revit_get_element_details` với đúng hai ID không tìm thấy phần tử nào. Kiểm tra lại bằng Revit API xác nhận không còn tường, tài liệu chưa bị sửa và hai loại tường vẫn giữ nguyên. Không lưu mô hình. Hai ID trên chỉ dùng để đối chiếu bản trích.

## Dùng cho lô khác

Nói “Tôi là QS, đối chiếu công tác xây tường 4D/5D từ bản trích Revit”. Nếu cần đọc trên ứng dụng đang mở, xác minh phiên và tài liệu trước. Chỉ đọc các phần tử đã giao. Công cụ `revit_wall_lot_review` chạy trên dữ liệu JSON đã trích, không tạo tường trong mô hình. Dùng một tài liệu và một lần sửa duy nhất cho phần hình học. Không ghép ID từ các tài liệu khác nhau.

| Trường | Dữ liệu cần chuyển |
|---|---|
| `snapshots` | Mỗi ID một [bản trích tường](verify-revit.md), kèm kích thước từ nguồn đối chiếu độc lập, tầng, Type và Width chuẩn. Nguồn, lần sửa khớp bảng QS. |
| `measurements` | Theo từng `wall_id`, gửi `area_m2` và `volume_m3` dạng chuỗi số có dấu chấm, `opening_count` bằng 0 đã kiểm tra. Lấy số đo gốc từ Revit, không tính ngược từ QS. |
| `bindings` | Mỗi dòng có `wall_id`, `schedule_code` ghép WBS và mã công việc bằng dấu gạch đứng, `boq_code` ghép mã BOQ và đơn vị, cũng phân cách bằng dấu gạch đứng. |
| `lot` | Đầu vào đầy đủ của `wall_lot_review`. Dùng một dòng QS cho một phần tử, count bằng 1. Kiểm độc lập các mã, nguồn, lịch, QA và giá. |

Mỗi phần tử cần đúng một liên kết WBS, công việc và mã BOQ. Không tự áp giá khi thiếu hoặc sai đơn vị. Công cụ chặn sai khác diện tích quá 0,000001 m² hoặc thể tích quá 0,000001 m³, hộp bao không đủ rộng và Type có nhiều bề dày. Đây là ngưỡng đối chiếu dữ liệu số của ví dụ, không phải dung sai thi công. Giới hạn 64 tường và 256 KiB mỗi lô. Với tường có cửa, biên dạng đặc biệt hoặc đo theo quy tắc trừ lỗ, chuyển QS xem xét riêng.

## Chạy lại bằng dữ liệu đã lưu

Từ thư mục gốc đã cài phụ thuộc, chạy `python -m examples.lots.revit_trial`. Nếu tải tệp từ trang, dùng lệnh sau với đường dẫn đầu vào tương ứng.

```powershell
python -m servers.local --root .test-revit-lot --project demo --mode read_only call revit_wall_lot_review "@lot-revit-input.json"
```

Hai lệnh này không gọi Autodesk. Để dựng lại bảng mẫu khi có openpyxl, chạy `python -m examples.lots.revit_trial --build` rồi `python -m servers.guide`. Không thay dữ liệu công khai bằng hồ sơ công trình.
