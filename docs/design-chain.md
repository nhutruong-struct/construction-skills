# Theo thay đổi thiết bị đến bản in thử

Đầu việc của chủ trì cơ điện là giải thích vì sao EQ-01 đổi quy cách ở tầng L1 và chỉ ra đúng bản cần kiểm lại. Dữ liệu mẫu liên kết bằng phiếu CHANGE-EQ01, thiết bị, tầng, bộ môn, lần sửa, tờ và khung nhìn. Mã tại từng nguồn có thể khác nhau. Thiếu bảng quy đổi thì trả lại mã cụ thể.

```powershell
python -B -m examples.workbench.csi_chain
python -B -m examples.workbench.design_chain --output .qa/design-01
```

Chọn thư mục chưa tồn tại. Đọc `report.json` trước, sau đó so `first/S-01-R03.pdf` và `corrected/S-01-R03.pdf` ở tỷ lệ 100%. Hai thư mục giữ riêng bản sai và bản sửa cùng tên. Trên [trang thực hành](../index.html#reviews), chọn R36 rồi tải PDF của từng tình huống.

| Người kiểm | Nguồn và thao tác | Kết quả phải giải thích |
|---|---|---|
| R27 · Kết cấu | So [phiếu MEP-11](equipment-loads.md) M01 và M02 với hai dòng gán tải K04, kiểm lại K05 | 10 → 13,2 kN. L11 thiếu 1,92 kN, L12 thiếu 1,28 kN. K05 đã gán đủ. EQ-02 vẫn 8 kN |
| R28 · Cơ điện | [So ba nguồn và phiếu đo](airflow-review.md) theo M-101 A → B, UID-D01 và UID-D02 | Mỗi cửa đổi 95 → 100 L/s. Cửa thứ nhất đo 94 L/s. Cửa thứ hai đo 381,6 m³/h, tương đương 106 L/s. Tổng 200 L/s nhưng từng cửa lệch −6 và +6 L/s, vượt mức mẫu 5 L/s. EQ-02 giữ 50 L/s |
| R29 · Dựng hình | EQ-01 từ 250 lên 300 mm, MEP-OLD-01 → MEP-NEW-01 | S-01/V-01 và S-02/V-02 phải xem lại. Tám tờ khác giữ nguyên trong danh mục mô hình. Thử bỏ một liên kết trả đúng EQ-01/S-02/V-02 |
| R30 · Phối hợp | Đối chiếu biên nhận tiền kiểm hai cặp mô hình với [lịch sử chủ đề](print-coordination.md) | 5 chủ đề giữ mã, 2 có đối chiếu một-một, BCF-08 tách nhánh chờ người nhận. BCF-07 ở L2 vẫn nối được. Không tự đóng chủ đề |
| R36 · Shopdrawing | Đối chiếu nền BK, VT-01, RFI-01 và CAD tại CHK-01. Kiểm từng đoạn 1.800 và 1.200 mm, rà danh sách ba bản nháp | Đoạn 3.000 mm ở 1∶50 cần 60 mm. Đo 57 mm thì giữ S-01 và tờ phụ thuộc S-02. S-03 độc lập. Đo lại 60 mm và khớp dấu tệp thì đủ để chuyển người kiểm |

`cad.json` chứa chi tiết theo bản trích, `shop.json` giữ từng kết quả rà bản vẽ, `topics.json` lưu lịch sử ghép chủ đề. `docs_propose_batch` chỉ xem trước danh mục. Gói in thử R03 có ba tờ, S-03 là đối chứng riêng của gói in. Chỉ S-01 và S-02 thuộc danh sách tờ thay đổi cần đối chiếu với phiếu chuyển. Đo vector tự động chỉ áp dụng đoạn có đánh dấu trong sáu PDF mẫu của kho. Hồ sơ khác cần phiếu đo có căn cứ và đúng dấu tệp.

## Xem sổ bàn giao

Với `--output`, mở `review.xlsx` khi có thư viện Excel hoặc dùng bảy CSV tương ứng. Lọc theo mã tờ, mã thiết bị hoặc chủ đề trước khi so. Tệp `report.json` lưu cả `first.measurements` và `corrected.measurements` để người nhận đối chiếu độc lập với PDF.

| Trang | CSV | Cách đọc |
|---|---|---|
| In thử | `print_checks.csv` | So từng tờ ở hai thư mục `first`, `corrected`. Kiểm dấu tệp, trang, khung nhìn, đoạn, tỷ lệ, sai lệch và tờ còn chờ. S-02 đo đủ 60 mm nhưng lần đầu vẫn phải chờ S-01. |
| Tờ và khung nhìn | `sheets.csv` | Mở lại hai tờ bị ảnh hưởng trong mười tờ. Tờ cũ và tên tệp PDF có thể đổi. |
| Phối hợp | `topics.csv` | Đối chiếu tám chủ đề. Chỉ chuyển trạng thái khi xác minh được quan hệ giữa các đối tượng. |
| Lưu lượng | `airflow.csv` | Tổng vẫn là 200 L/s. D01 thiếu 6 L/s và D02 thừa 6 L/s so với thiết kế B. |
| Tải thiết bị | `loads.csv` | M02 yêu cầu 13,2 kN. Bản gán cũ thiếu 3,2 kN. Sau cập nhật đã gán đủ. |
| Bản trích CSI | `csi_runs.csv` | Đọc hai lần tính của từng sản phẩm, gồm hệ trục, đơn vị, trường hợp tải, tổ hợp và dấu bảng gán tải. |
| Chuyển phản lực | `transfer.csv` | Kiểm căn cứ và mã dòng trước khi xem chênh giữa ETABS và SAFE. |

## Kiểm riêng bản trích CSI

`csi.json` chạy lại bốn cặp bản xuất ETABS, SAFE, SAP2000 và CSiBridge. Từng cặp qua `csi_tables_import`, `csi_model_audit` và `csi_results_compare`. Dòng C04 lần lượt lệch +5, −10, +2, −1 kN. Khi chuyển ETABS sang SAFE, cùng dòng đổi 435 → 450 kN. Giữ chênh 15 kN cho kỹ sư xem xét riêng. Không quy chênh lệch này thành tải của EQ-01.

Tất cả dữ liệu giả định. Chưa gọi API, chạy tính, kết luận an toàn kết cấu, in qua trình điều khiển, ký hoặc phát hành hồ sơ.
