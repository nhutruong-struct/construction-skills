# Kiểm thử tệp IFC, IDS, BCF và DXF

Các ví dụ dùng dữ liệu tổng hợp trong [openbim](../examples/openbim) và [dxf](../examples/dxf). Chạy từ thư mục gốc, trong môi trường Python riêng. Bài kiểm thử tạo kho SQLite tạm, dùng quy trình duyệt giả lập riêng trong kho đó và tự dọn dữ liệu khi kết thúc.

```shell
python -m pip install -r requirements-phase1.txt
python -m unittest tests.test_openbim -v
```

## Thử quy trình IFC → IDS → BCF

Đăng ký hai tệp theo hai mã khác nhau. Ví dụ dùng cú pháp truyền JSON của Bash hoặc PowerShell 7.3 trở lên.

```shell
python -m servers.local --project demo add walls examples/openbim/walls.ifc
python -m servers.local --project demo add w01 examples/openbim/walls.ids
python -m servers.local --project demo call ifc_index '{"model_id":"walls"}'
python -m servers.local --project demo call ifc_validate_ids '{"model_id":"walls","ids_id":"w01"}'
```

Kết quả mong đợi gồm 12 cặp yêu cầu–phần tử, 2 cặp vi phạm, 0 đặc tả bỏ qua và `verdict=fail`. Lấy giá trị `report_id` của lần kiểm IDS thay vào `REPORT_ID` ở cả hai lệnh sau. Xem hàng bằng chứng trước khi đề xuất BCF.

```shell
python -m servers.local --project demo call read_report '{"report_id":"REPORT_ID","cursor":null,"limit":20}'
python -m servers.local --project demo --mode plan_and_approve call bcf_propose_topics '{"findings_id":"REPORT_ID","bcf_id":null,"action":"create"}'
```

Tường 11 thiếu trường, tường 12 có chuỗi rỗng. Đối chiếu với [hai dòng đối chứng](../examples/ids-page.json). Lấy `proposal_id` lập `plan_actions` cho mã đích mới, `revision="absent"`. Chỉ sau khi người có trách nhiệm xem và duyệt kế hoạch, `execute_plan` mới tạo bản sao trong kho dự án.

Trong ví dụ sau, thay `PROPOSAL_ID`, `PLAN_ID` và `PLAN_HASH` bằng kết quả thực tế của từng bước. Người duyệt kiểm tra toàn bộ báo cáo. Thêm `--dialog` sau mã kế hoạch trong lệnh `approve` để bấm duyệt mà không cần nhập mã băm. Bỏ qua các bước thực thi và xuất nếu chưa được duyệt. Chọn mã đích và tên tệp chưa sử dụng.

```shell
python -m servers.local --project demo --mode plan_and_approve call plan_actions '{"target_id":"issues01","revision":"absent","proposal_ids":["PROPOSAL_ID"]}'
python -m servers.local --project demo --mode plan_and_approve review PLAN_ID
python -m servers.local --project demo --mode plan_and_approve approve PLAN_ID
python -m servers.local --project demo --mode plan_and_approve call execute_plan '{"plan_id":"PLAN_ID","plan_hash":"PLAN_HASH","idempotency_key":"demo-bcf-01"}'
python -m servers.local --project demo export issues01 issues01.bcf
```

Trong [bộ kiểm thử](../tests/test_openbim.py), lệnh tạo trước khi duyệt phải thất bại. Bản đã duyệt được đọc lại bằng `bcf-client`, độc lập với bộ ghi XML và ZIP. Kiểm tra phiên bản, danh mục giá trị, số topic, UUID, tiêu đề gắn IFC GlobalId và trạng thái mở. Đây là kiểm tra tương thích bằng thư viện. Vẫn cần nghiệm thu trực quan trong ứng dụng BCF đích trước khi đưa vào quy trình thực tế.

### Giới hạn

- `ifc_index` đọc IFC-SPF UTF-8 đến 32 MiB, đúng một `IfcProject`. Ghi nhận đơn vị, định danh, lớp và vùng chứa của `IfcElement`. Kiểm tra cấu trúc mẫu bằng IfcOpenShell trong bài thử. Chưa chạy toàn bộ quy tắc EXPRESS hay xác nhận độ chính xác hình học.
- `ifc_validate_ids` dùng IfcTester với XSD cục bộ, từ chối DTD và IDS lớn hơn 2 MiB. `checked` và `failed` tính từng cặp yêu cầu–phần tử. `skipped` đếm **đặc tả** sai phiên bản IFC vì không thể xác định tập phần tử áp dụng của chúng. Khi phát hiện vi phạm, kể cả thiếu tập bắt buộc hoặc có phần tử thuộc tập cấm, kết luận `fail` dù `failed=0`. Nếu không có lỗi đã biết nhưng đã bỏ qua đặc tả, kết luận `incomplete`.
- `bcf_propose_topics` nhận báo cáo hoặc JSON kết quả có `report_id`. Mỗi dòng `fail` tạo một topic mới theo [BCF-XML 3.0](https://github.com/buildingSMART/BCF-XML/blob/release_3_0/Documentation/README.md), giới hạn từ 1 đến 1.000 topic. Xem lại nguồn, vì `unknown` không sinh topic. Tệp chứa mô tả và định danh. Chưa tạo camera, ảnh hoặc vùng chọn 3D, chưa sửa hay đóng topic và chưa gửi CDE.

## So sánh phiên bản, mã phân loại và va chạm

Đăng ký từng tệp bằng lệnh `add` như trên, lấy tên tệp bỏ đuôi làm mã. Riêng `geometry.ifc` phải có mã `geometry` vì [federation.json](../examples/openbim/federation.json) tham chiếu đúng mã cùng SHA-256 của tệp. Nếu thay đổi nội dung hoặc xuống dòng, phải xác minh rồi cập nhật tham chiếu.

| Bộ tệp trong `examples/openbim/` | Phép thử | Kết quả mong đợi |
|---|---|---|
| `legacy.ifc`, `geometry.ifc`, `infra.ifc` | Lập chỉ mục từng tệp | `IFC2X3` có 1 phần tử, `IFC4` có 3, `IFC4X3_ADD2` có 1. Tệp ADD2 chỉ chứa tường để thử schema |
| `geometry.ifc`, `dictionary.json` | Kiểm mã giả lập của bảng DEMO-1 | Một mã được chấp nhận, một mã hết hiệu lực và một phần tử thiếu mã |
| `geometry.ifc`, `federation.json`, `set0.json`, `set1.json`, `set2.json` | Đối chiếu W0 với W1, sau đó W0 với W2 | Một điểm xuyên với khoảng đo 200 mm. Khe thứ hai rộng 40 mm, vi phạm ngưỡng thử 50 mm và đạt ngưỡng thử 30 mm |
| `geometry.ifc`, `revised.ifc`, `measurement.json`, `tolerance.json` | So `NetSideArea` theo GUID | Thêm 1, bỏ 1, đổi 1, không có trường hợp mơ hồ. W0 tăng từ 6 lên 6,3 m² |

```shell
python -m servers.local --project demo call bim_check_classification '{"model_id":"geometry","dictionary_id":"dictionary","system":"Uniclass"}'
python -m servers.local --project demo call bim_detect_clashes '{"federation_id":"federation","set_a_id":"set0","set_b_id":"set1","kind":"hard","threshold_mm":0,"tolerance_mm":2}'
python -m servers.local --project demo call bim_detect_clashes '{"federation_id":"federation","set_a_id":"set0","set_b_id":"set2","kind":"clearance","threshold_mm":50,"tolerance_mm":0}'
python -m servers.local --project demo call qto_diff '{"before_id":"geometry","after_id":"revised","measurement_id":"measurement","tolerance_id":"tolerance"}'
```

- Mã `DEMO-OK` và `DEMO-OLD` hoàn toàn giả lập. Cần từ điển dự án đã được phép sử dụng. So đúng tên `IfcClassification.Name`, phiên bản `Edition` và mã tham chiếu. Tính số phần tử bị ảnh hưởng, kể cả mã kế thừa từ type.
- Chỉ ghép 1–4 mô hình đã được xác nhận cùng hệ tọa độ thực tế, có đơn vị chiều dài và đúng mã băm. Bộ kiểm không tự chuyển hệ. Hai tập GUID rời nhau, tối đa 100 mã mỗi tập. `hard` và `soft` dùng dung sai xuyên và đặt ngưỡng khoảng hở bằng 0. Với `soft`, tập A phải chứa sẵn các khối vùng bảo trì và khai báo `service_envelopes=true`. `clearance` yêu cầu ngưỡng dương và dung sai bằng 0. Mọi trị số ở trên chỉ phục vụ thử nghiệm. Kiểm riêng `unresolved` cho đối tượng thiếu hình hoặc cặp chỉ có tiếp xúc bề mặt mà engine không xác nhận được giao khối.
- So khối lượng trên hai bản cùng `IfcProject.GlobalId`. Mỗi tên đại lượng phải khớp duy nhất một Qto trực tiếp trên phần tử, theo mét, mét vuông hoặc mét khối, không tiền tố. Thiếu đại lượng, đơn vị không phù hợp, đổi lớp hoặc trùng GUID đưa vào `ambiguous`. Đổi GUID có thể xuất hiện thành cặp xóa và thêm. Cần đối soát thủ công trước khi dùng số liệu để lập BOQ.

## DXF trên bản sao

Nạp `examples/dxf/plan.dxf`, `standard.json` và `layers.json` theo các mã `plan`, `standard`, `layers`. Thay `REVISION` bằng kết quả `inspect_asset`. Dùng một mã đích mới ở bước lập kế hoạch như khi tạo BCF.

```shell
python -m servers.local --project demo call cad_audit '{"drawing_id":"plan","standard_id":"standard"}'
python -m servers.local --project demo call inspect_asset '{"asset_id":"plan"}'
python -m servers.local --project demo --mode plan_and_approve call cad_propose_layers '{"drawing_id":"plan","revision":"REVISION","layer_table_id":"layers"}'
```

Mẫu có hai sai lệch. Đổi màu ACI của `A-WALL` từ 1 sang 3 và tạo `A-DOOR` màu 2. Đọc lại bản sao, kiểm cùng tiêu chuẩn sẽ còn 0 sai lệch. Thử đổi `LOCKED` phải bị chặn và tệp nguồn phải giữ nguyên.

Phạm vi gồm DXF dạng văn bản UTF-8 từ R2007, tối đa 32 MiB. Kiểm tên lớp, màu ACI, kiểu nét có sẵn, sự có mặt của định nghĩa block, layout và kiểu kích thước, cùng mẫu hatch ở các không gian bản vẽ. Chưa kiểm đầy đủ nội dung block lồng, đối tượng độc quyền hay bản vẽ tham chiếu ngoài. Không tự mở DWG hoặc kết nối AutoCAD. Chỉ dùng mẫu nhỏ đã kiểm soát nguồn. Các thư viện native xử lý tệp chưa được cô lập trong sandbox riêng.
