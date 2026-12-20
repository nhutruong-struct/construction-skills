# Nhận việc theo vai trò và bộ hồ sơ

[Lộ trình 0.28](history/implementation-027-035.md#v0-28) · [Câu thử theo nghề](../ROADMAP.md#role-routing) · [Kiểm định tuyến](../tests/test_role_assignments.py)

Gọi `work_route` với lời giao việc trong `statement`, vị trí đã xác định trong `role_id` và danh mục công cụ kết nối thực có trong `client_tools`. Khi làm ngoại tuyến, để danh mục này là `[]`. Gợi ý chỉ cho biết bước tiếp theo. Lệnh không đọc tệp dự án, không gọi ứng dụng và không cấp quyền.

Ví dụ, với `vn-planning-engineer`, câu “So tiến độ tuần theo từng mũi giữa kế hoạch, thực hiện và nghiệm thu” dẫn tới `progress_quantity_track`. Cần bảng công việc đã nhập, kế hoạch theo ngày, khối lượng được giao, phiếu sản lượng và biên bản cùng ngày chốt. Nếu chỉ có tệp MPP hoặc bản in PDF, xin bảng công việc và lịch đã xuất. Đối chiếu hai lần chốt có đổi TaskUID là yêu cầu riêng, cần thêm hai bản chốt và bảng chuyển mã.

## Đọc câu trả lời

| Trạng thái | Cách tiếp tục |
|---|---|
| `ready` | Kiểm vai trò, sản phẩm, hướng dẫn trong `next_step` và phạm vi nguồn trước khi dùng công cụ. Bài tập dùng dữ liệu giả. |
| `clarify` | Hỏi một câu để tách hai vai trò, hai nguồn hoặc xác định phần việc còn lại sau khi người giao loại trừ một thao tác. |
| `needs_input` | Xin đúng hồ sơ và lần sửa hoặc xác định tài liệu, phiên đích. Thiếu nguồn không dẫn đến đọc trực tiếp ứng dụng. |
| `unavailable` | Dừng nếu bị từ chối quyền hoặc kết quả chưa rõ. Khi `intent` là `unsupported_assignment`, giữ riêng yêu cầu và các nguồn cần kiểm. Không thay bằng một lệnh gần tên. |

## Kết quả v0.36.0

[Toàn bộ 108 câu](acceptance-35.md) đã chọn đúng công việc theo vai trò. Mỗi vị trí có câu gốc, một cách diễn đạt khác và một yêu cầu cho hồ sơ bổ sung. Với yêu cầu bổ sung, đối chiếu `profile` và dùng duy nhất `source_id`. Bộ kiểm còn chạy ba biến thể trên từng câu, tổng cộng 324 trường hợp dừng do thiếu nguồn, quyền đọc hoặc phiên đích. Cụm “biên bản kiểm. Revit đang mở.” giữ nguyên vai trò đã xác định. Nhắc tên ứng dụng không cấp quyền kết nối.

## Phạm vi đã kiểm ở 0.28

36 câu gốc và 36 cách diễn đạt khác đều dẫn tới lệnh của công việc đã có. Bộ thử đọc trực tiếp 72 câu trong bốn phụ lục nghề và ghép với 36 tình huống gốc. Các cụm như “đã làm”, “biên bản”, “kế hoạch” được xét cùng nhau theo vai trò. Mã đối tượng và số lượng trong ví dụ có thể thay đổi.

Trong 36 câu cho phần bổ sung, ba câu dùng được phần kiểm đã có ở [0.27](evidence.md).

- R22 dùng `survey_point_compare` để kiểm trạm và ngày theo sổ đợt đo. Giữ riêng kết quả sai lệch tọa độ.
- R31 dùng `cde_check_delivery` với năm nguồn. Khớp tên gói chưa chứng minh nội dung tệp nhận được trùng với bản đã kiểm.
- R33 dùng `fm_workorder_review` để tách phiếu quá hạn kỳ trước khỏi tỷ lệ hoàn tất đúng hạn trong tháng.

33 câu còn lại ở mốc 0.28 không hiển thị công cụ thực hiện. Các đợt tiếp theo chỉ bật từng hồ sơ khi [danh mục](../servers/practice.py) đã có mục cho đúng vai trò và chế độ hiện tại đã cấp lệnh. Khi đó, dùng `source_id` của hồ sơ bổ sung có trường `profile` theo hướng dẫn. Kiểm phạm vi, ngày chốt và lần sửa trước khi chuyển sang bước tiếp theo.

## Kiểm lại ngoại tuyến

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_role_assignments tests.test_professional_prompts
```

Bộ kiểm dùng tên công cụ giả lập để thử từ chối quyền, thiếu đích và thiếu nguồn ngay cả khi câu nhắc đến Revit đang mở. Còn có ca người giao đổi vai trò, phủ định một việc, yêu cầu việc khác và chỉ kích hoạt một hồ sơ. Đây là phép thử chọn bước tiếp theo, tách riêng khỏi số ca nghiệm thu nghiệp vụ.
