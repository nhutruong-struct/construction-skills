# L05 và L06 · Bàn giao tệp BIM và biên nhận theo vòng

[Mẫu liên thông](../examples/workbench/handoff_delivery.py) · [Bài đối chứng](../tests/test_handoff_delivery.py) · [Nguồn IFC mẫu](../examples/workbench/delivery_versions.py) · [Sổ giấy phép và vận hành](permit-operations.md)

Hai tuyến dùng dữ liệu giả định, khu B, ngày chốt 31/07/2026. Mỗi lần gửi và nhận chạy trong kho thử riêng. Hàm `run()` dùng `replay.run_role` để qua lệnh Hub và đọc lại báo cáo. Các mã trong `sources` là mã của mẫu. Dấu SHA-256 của IFC tính trên byte đã giải mã Base64. Dấu của bảng, dòng hoặc bộ hồ sơ tính trên JSON do `servers.storage.encode` tạo.

## L05 · Quản lý BIM chuyển vị trí tài sản cho quản lý vận hành

R31 nhận P01.ifc R2. Bản V03 khác nội dung V02. Chỉ có biên bản cũ thì P01 phải chờ, chưa chuyển vị trí sang sổ vận hành. Khi có QC-P01-V03 đúng dấu và biên nhận, R31 xác định các gói nhận chuyển tiếp P04 và P05 cần kiểm lại. P02 vẫn đủ căn cứ và P03 vẫn thiếu kế hoạch nhóm.

R33 nhận mã thiết bị, tầng và phòng từ `data.assets`. Mã sê-ri và hệ thống đến từ danh mục riêng của vận hành. So với sổ phòng và phiếu chuyển ngày 21/07. Bộ đọc STEP chỉ hỗ trợ bản trích giả định trong mẫu.

| Chỉ số | V02 | V03 sau kiểm, sổ EQ-01 chưa cập nhật |
|---|---:|---:|
| Tài sản đổi vị trí | 0 | 1 |
| Gói chuyển tiếp cần kiểm lại | 0 | 2 |
| Phiếu giữ chờ xác minh | 0 | 1 |
| Phiếu trong sổ chuyển ca | 2 | 2 |
| Tỷ lệ tháng 7 | 9/11 | 9/11 |

EQ-01 SN01 tầng L1 chuyển từ P101 sang P201. Giữ WO-12 hạn 25/06 trong sổ chuyển ca. Khi sổ đã khớp P201, vẫn phải theo WO-12 đến khi có riêng BB-12 ngày 24/07. Lúc đó chỉ còn WO-11 của EQ-02 SN02 tầng L2 phòng P102. Tỷ lệ trong tháng giữ 81,82%. Trưởng ca và trưởng kỹ thuật nhận bảng, công cụ không đóng phiếu.

## L06 · Hồ sơ giấy phép chuyển tờ cần kiểm cho quản lý BIM

R32 có PH-02 của KT-01 R04 gửi ngày 14/07. PH-01 cho R03 gửi sau vào 24/07 và nhận BN-01 ngày 25/07. Ghép theo yêu cầu, vòng và tờ. R31 đọc từng tờ có phản hồi rồi so với bản kê P01 R2 V02 và biên nhận giao BIM riêng.

| Chỉ số | Trước PH-01 | Sau BN-01 |
|---|---:|---:|
| Vòng có biên nhận giấy phép | 0 | 1 |
| Vòng chờ | 2 | 1 |
| Tờ chưa ghép được với gói BIM hiện tại | 0 | 1 |
| Diện tích R04, m² | 4.820 | 4.820 |
| Chênh diện tích R04, m² | 0 | 0 |
| Gói BIM có đủ căn cứ | 2 | 2 |

BN-01 chỉ gắn với YC-01. R31 giữ R03 liên quan V01 để đối chiếu lịch sử. RC-P01-V02 tiếp tục gắn với R04 trong sổ BIM. Thử tráo hai loại biên nhận theo cả hai chiều đều phải giữ chờ. Người phụ trách hồ sơ và pháp chế kiểm biên nhận PH-02 cùng chủ trì kiến trúc. Không suy thời hạn hoặc kết luận hồ sơ đủ điều kiện.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_handoff_delivery
```
