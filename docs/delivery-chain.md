# Khi một tệp IFC đổi nội dung mà vẫn giữ tên

Mục tiêu là xác định bản nào đã được kiểm, tài sản nào đổi phòng, hồ sơ nào phải trả lại và phiếu nào chuyển ca. Bên nhận đối chiếu từng danh mục độc lập. Hai bản IFC mẫu chỉ chứa phần trích của hai thiết bị cần kiểm vị trí, không dùng chúng làm danh sách tài sản phải có.

```powershell
python -B -m examples.workbench.delivery_chain --output .qa/ban-giao-01
```

Mở `report.json`, sáu CSV hoặc `review.xlsx` khi có thư viện. Hai bản `V02/P01.ifc` và `V03/P01.ifc` được ghi vào thư mục mới để kiểm lại SHA-256. Không kết nối hoặc đồng bộ nơi lưu trữ.

| Người nhận | Bằng chứng phải xem | Đối chứng giả định |
|---|---|---|
| [R35 · Tư vấn BIM](asset-requirements.md) | EIR-EQ bản E02 và danh mục do bên thuê cấp, đủ 50 thiết bị | Trước có 47/50 = 94%. Sau có 48/50 = 96% so ngưỡng mẫu 95%. Thiếu EQ-49 và EQ-50. Dòng EQ-01 lặp không tăng số đạt |
| R34 · Chuyên gia kỹ thuật BIM | Kiểm danh mục đối tượng độc lập trước khi chạy bộ quy tắc. Chuyển kết quả từng thuộc tính sang R35 | Riêng ca 12 tường có 7 áp dụng, 4 ngoài phạm vi, 1 chưa phân loại. Trong 7 tường, 5 đạt, 2 lỗi. W07 làm mẫu số tăng từ 6 lên 7 |
| [R31 · Quản lý BIM](delivery-versions.md) | P01.ifc cùng R2, V03 đổi nội dung. Đối chiếu tệp với phiếu nhận và biên bản kiểm đúng phiên bản | Chờ khi còn biên bản cũ. Sau khi kiểm lại chỉ mở lại P04 và P05. P02 giữ nguyên. P03 vẫn thiếu kế hoạch nhóm |
| [R32 · Hồ sơ giấy phép](permit-operations.md) | KT-01 R04 có 4.820 m², đủ biên nhận BIM RC-P01-V03 | Chênh diện tích 0 nhưng phải chờ biên nhận giấy phép BN-02. BN-01 của R03 chỉ áp dụng vòng trước |
| R33 · Vận hành | Phiếu chuyển, sổ tài sản và bằng chứng đóng phiếu | EQ-01, SN01, L1 từ P101 sang P201. Trong lúc sổ chưa đổi giữ WO-12. EQ-02, SN02 tại P102 không đổi. Sau xác nhận và đóng WO-12 còn WO-11. Tỷ lệ tháng 7 luôn 9/11 = 81,82% |

Trong mẫu này, MATCH-FM-01 giới hạn ở EQ-01 và EQ-02. Đối chiếu mốc bàn giao M2 với đợt thí điểm FM-PILOT, mã nhóm HVAC với mã hệ VENT theo bảng chuyển giao mẫu. Không dùng bảng quy đổi này cho dự án khác. Tách giờ máy khỏi hạn theo ngày. Chưa cấp phép, nghiệm thu tại nơi giao nhận, tác động thiết bị hoặc đóng phiếu trên hệ thống thật.
