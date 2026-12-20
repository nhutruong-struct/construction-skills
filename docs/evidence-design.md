# Kiểm căn cứ cho tọa độ hoàn công và tệp giao nộp BIM

E05 và E06 bổ sung bằng chứng vào các lệnh hiện có. Dùng [kho thử riêng](workbench.md) và đăng ký bản sao được phép đọc trước khi gọi Hub. Các đối số vẫn nhận mã tài liệu trong kho dự án. Tên tệp trong bảng giao nộp chỉ dùng để đối chiếu danh mục và loại tệp.

## E05 · Trạm và ngày của điểm hoàn công

Gọi `survey_point_compare` với `mode: "as_built"` và bốn mã nguồn hiện có. Trong gói JSON của `observed_id`, thêm `campaign_id` trỏ đến sổ đợt đo riêng. Giữ cấu trúc `scope`, `revision` và `rows` hoặc `table_id` theo [hợp đồng khảo sát](design-inputs.md). Ghi `station` và `date` trên từng dòng thực đo, cùng `survey_id`, `point_id` và `zone` đã dùng cho tọa độ. Dùng ngày dạng `YYYY-MM-DD` hoặc ô ngày không có giờ trong XLSX. Số đo nhận m hoặc mm. Chênh lệch bằng thực đo trừ thiết kế và được trả bằng mm.

Ví dụ sổ đợt đo đăng ký bằng mã `hc-campaign`.

```json
{
  "scope": "B-demo",
  "revision": "S01",
  "as_of": "2026-07-24",
  "observed_id": "sd-hc-observed",
  "observed_revision": "R2",
  "rows": [
    {"survey_id": "HC", "point_id": "P7", "zone": "Sân", "station": "T07", "date": "2026-07-24"},
    {"survey_id": "HC", "point_id": "P8", "zone": "Sân", "station": "T08", "date": "2026-07-24"}
  ]
}
```

Sổ khớp phạm vi, mã và lần sửa nguồn quan sát. Mỗi điểm cần một dòng theo đúng đợt đo và mã điểm, cùng khu, trạm và ngày. Ngày đo phải tới ngày chốt hoặc sớm hơn. Dòng thiếu hoặc lặp trong sổ giữ riêng điểm liên quan. Nếu chính sổ sai phạm vi hay lần sửa, tất cả điểm dựa vào sổ đó cần bổ sung nguồn.

- `coordinate_outcome` và `dx_mm`, `dy_mm`, `dz_mm` ghi kết quả tọa độ độc lập với sổ đợt đo.
- `campaign_state` nhận `verified`, `missing`, `mismatch`, `ambiguous` hoặc `invalid`. Xem `campaign_detail`, các trường trạm/ngày của hai nguồn và `campaign_source` theo mã tệp, lần sửa, dòng.
- `handoff_ready` cần cả tọa độ đạt và sổ đã xác minh. Nếu chỉ chạy bộ nguồn tọa độ cũ, `outcome` tiếp tục ghi kết quả tọa độ và `handoff_ready` bằng `false`. Khi có khai sổ, trạm hoặc ngày, điểm khớp tọa độ nhưng vướng căn cứ chuyển sang `unknown`.

Ca E05 có P7 lệch +3, −2, +1 mm và P8 lệch +4, 0, 0 mm. Khi P7 ghi T99 hoặc ngày 04/03/2080, giữ số chênh và yêu cầu tổ trắc đạc đối chiếu P7. P8 đủ hồ sơ vẫn chuyển được cho kỹ sư thi công. Bản sửa có căn cứ dùng mã quan sát và mã sổ mới, giữ nguyên cả hai tệp đã đăng ký trước đó.

## E06 · Danh mục và bản sao tệp giao nộp

Dùng nhánh năm nguồn của [`cde_check_delivery`](delivery-inputs.md). Trong JSON `review_evidence_id` đã khớp phạm vi, mốc, ngày chốt và lần sửa kế hoạch, bổ sung các trường sau vào đúng `package_id`.

| Dòng | Thêm khi kiểm bản sao |
|---|---|
| `received` | `sha256` của tệp lúc nhận và `file_asset_id` của bản sao tệp nhận đã đăng ký |
| `checks` | `sha256` của tệp được kiểm theo biên bản. Thêm `file_asset_id` nếu cũng có bản sao riêng của tệp bên kiểm |

Dùng mã SHA-256 gồm 64 ký tự hex thường. `file_asset_id` nhận mã tài sản ASCII trong kho hiện tại. Giữ nguyên `asset_id` nếu hồ sơ đang dùng trường đó cho mã thiết bị BIM. Lệnh đọc bytes bản sao bằng mã đã đăng ký, kiểm loại lưu trong kho khớp hậu tố tên tệp, rồi tính lại SHA-256. Khi cả hai bên có mã bản sao, lệnh đọc và so cả hai. Chỉ các loại tệp được kho hỗ trợ mới kiểm bytes; dùng [hướng dẫn kho cục bộ](workbench.md) để nhập bản sao.

- `catalog_outcome` là kết quả kiểm kế hoạch, danh mục và bằng chứng nghiệp vụ. `content_state` là `metadata_only`, `missing`, `mismatch` hoặc `checked`. Xem `content_detail` cùng các dấu đã khai và dấu đọc được từ bản sao.
- Hai dấu khai khác nhau hoặc dấu đọc lại khác dấu khai làm dòng gói đó `fail`. Khi thiếu dấu hoặc bản sao, dòng chờ `unknown` nếu danh mục vẫn đủ. `content_verified` chỉ bật sau khi khớp dấu trên hồ sơ với bytes đã đọc.
- `file_handoff_ready` cần cả danh mục đạt và nội dung đã đối chiếu bằng SHA-256. `ready` của bộ nguồn cũ vẫn dùng để xem trạng thái danh mục và `file_handoff_ready` bằng `false`. Nhánh ba nguồn giữ hợp đồng bảng kê hiện có.

Ca E06 có P01 cùng tên và R2 nhưng dấu nhận khác dấu biên bản. Chỉ giữ P01. P02 có bản sao khớp giữ trạng thái đủ căn cứ. Khi người kiểm phát hành biên bản thay thế, đăng ký hồ sơ mới và đọc lại bản sao. Bản nháp chỉ xác minh các bên cùng dẫn đến bytes đã kiểm. Đánh giá cấu trúc IFC và việc phê duyệt, phát hành hay đồng bộ thuộc bước chuyên môn có thẩm quyền.

## Chạy bài kiểm ngoại tuyến

Bộ kiểm dùng SQLite trong bộ nhớ với lệnh Hub thật, đọc lại tệp JSON, báo cáo và mã CSV. Ca giả định gồm nguồn khớp, mâu thuẫn, sửa có căn cứ và dòng độc lập. Khi mở hồ sơ của đơn vị, ghi nguồn, lần sửa, chỉ số cần giữ và người xác nhận trước khi thử.

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_evidence_design -v
```
