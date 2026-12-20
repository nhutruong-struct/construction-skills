# Chọn bước tiếp phù hợp với vị trí công việc

Nhân viên có thể nói “Tôi là QS, hôm nay cần bóc khối lượng tường xây”. AI gọi `work_route` để tìm vị trí, nhận diện đầu việc và chọn một bước tiếp theo. Nếu chưa rõ nguồn, hỏi về bản trích xuất, quy tắc đo và lần sửa. Nếu chưa có hồ sơ, chuyển sang bài tập với dữ liệu giả.

## Chọn vị trí và phụ lục tổ thợ

Với câu “Tôi là thợ sắt”, `onboarding_start` trả về `vn-foreman`, kèm [phụ lục tổ sắt](../skills/vn-foreman/references/crews/vn-rebar-worker.md) và [mẫu sổ](../skills/vn-foreman/templates/vn-rebar-worker.csv). Đội trưởng hoặc người phụ trách thầu phụ nhỏ nhập thay. Trên trang, chọn tổ ngay dưới sản phẩm của đội trưởng. Sổ chung và từng tổ có bản nháp riêng. Thẻ JSON mang mã thợ cũ mở lại ở đúng tổ. Nếu nêu hai tổ, chọn sổ cần ghi trước.

[Từ điển vị trí](../schemas/roles.json) chứa chức danh và nhóm cần hỏi rõ. [Luật tác vụ](../schemas/route-rules.json) chứa nhóm từ, mẫu nhận dạng, tên tổ, lệnh và cặp câu phân biệt các vị trí mới. Khi thêm từ đồng nghĩa, cập nhật đúng nhóm trong dữ liệu rồi chạy `python -B -m unittest tests.test_routing tests.test_round_two`. Không gán quyền thao tác từ chức danh.

## Tiến độ và dự toán qua hai lần sửa

Với câu “Đối soát WBS và BOQ hai lần sửa từ bản trích”, `work_route` gợi ý `bim_link_4d5d` và `read_report`. Chuẩn bị bốn JSON trong cùng phạm vi. Tách trường hợp công tác xây tường có yêu cầu QA hoặc mô hình đang mở theo đúng quy trình riêng. Xem [cấu trúc đầu vào và cách kiểm](link-4d5d.md).

## Đối chiếu va chạm Navisworks

Khi nhận câu “So bản trích va chạm Navisworks với bảng kiểm Clash Detective”, Hub đề xuất `navis_reconcile_saved` để đối chiếu ba báo cáo với bảng kiểm độc lập. Nếu chỉ có báo cáo kết quả đã lưu, `navis_check_saved_clashes` hỗ trợ rà bản trích đó. Ghi rõ bằng chứng đã có và phần còn thiếu. Cả hai lệnh đều làm việc ngoại tuyến và không cấp quyền chạy lại phép kiểm. Xem [bộ thử](navis-trial.md).

## Bảng thống kê cốt thép từ Revit

BBS (Bar Bending Schedule) là bảng thống kê cốt thép theo mã thanh (Mark). Với vai trò QS (kỹ sư khối lượng), có thể giao việc bằng tiếng Việt có dấu hoặc không dấu.

| Yêu cầu | Bước đầu tiên |
|---|---|
| “Tôi là QS, lập BBS thép dầm từ bản trích Revit.” | Theo `rebar-bbs`, Hub chỉ đề nghị `revit_bbs_review`. Danh sách `client_tools` trống kể cả khi có RevitBridge. |
| “Boc rieng cot thep mong tu ban trich RVT.” | Cùng tuyến BBS. Có thể yêu cầu thống kê thanh, kiểm thép đai, uốn móc hoặc đối chiếu phương án cắt. |
| “Kiểm thép đai và phương án cắt trên Revit đang mở.” | Theo `live-revit` và `rebar-bbs`, ưu tiên RevitBridge. Xác minh mã tiến trình (PID), giờ mở và tài liệu. Chỉ đọc các ID thanh và cấu kiện chủ được giao. Chỉ chuyển sang `revit_bbs_review` khi đủ bản trích cùng lần sửa. |
| “Đo bê tông cốt thép kèm bốn thanh thép thẳng đã đo từ bản trích Revit.” | Giữ tuyến `revit_concrete_review` cho bê tông và phần thanh thẳng đã đo kèm theo. |

Với mỗi phần tử cốt thép (Rebar) đơn hoặc bộ thanh đều nhau, kiểm Mark duy nhất, ID thanh, loại, hình, móc, cấu kiện chủ, mã cấu kiện, tầng, vai trò, mác thép, đường kính và số lượng. Đối chiếu từng đoạn thẳng và cung uốn theo đường tim. Chiều dài khai triển của một thanh (mm) đã gồm uốn và móc. Phần nối chồng đã nằm trong số đo, không cộng thêm. Khi có bản trước, đối chiếu thay đổi theo Mark.

Báo **khối lượng lý thuyết** theo kg. Phương án cắt và hao cắt chỉ để minh họa. Kiểm riêng chiều dài cây và hao đường cắt (mm) cho từng thanh, kể cả thanh cuối. Giữ kết quả để người phụ trách rà soát. Không suy đoán cấu tạo hay chỉ đạo gia công. Yêu cầu chỉ thiết kế, bố trí hoặc dựng thép không chọn BBS.

Nếu chưa rõ nguồn Revit, thiếu dữ liệu thanh hoặc Hub chưa bật bộ kiểm, `work_route` trả `needs_input` và để trống cả hai danh sách công cụ. Nêu cả bản trích và mô hình đang mở hoặc báo sai tài liệu, lần sửa sẽ trả `clarify`. Khi thấy RevitBridge nhưng thiếu lệnh xác minh đích, dừng tại cầu nối đó. Dừng cả khi bị từ chối quyền hoặc kết quả chưa rõ.

## Bê tông và ván khuôn từ Revit

“Tôi là QS, bóc bê tông cốt thép (BTCT) và ván khuôn móng, cột, dầm, sàn từ bản trích Revit.” Hub đề nghị riêng `revit_concrete_review` và để trống `client_tools`, kể cả khi có RevitBridge. Có thể nói “cốp pha” thay cho “ván khuôn”. Không cần nêu 4D (tiến độ) hay 5D (chi phí) để chọn bộ kiểm này.

“Kiểm khối lượng BTCT 4D/5D trên Revit đang mở.” Ưu tiên RevitBridge theo `live-revit`. Xác minh mã tiến trình (PID), giờ mở và tài liệu rồi đọc đúng ID được giao. Dùng `revit_get_element_details`, `revit_get_type_parameters` và `revit_get_element_parameters` nếu có. Chỉ dùng bộ kiểm trong Hub sau khi có đủ bản trích cùng lần sửa.

- Xác nhận mỗi cấu kiện là khối hộp chữ nhật theo cùng hệ trục. Đối chiếu ID, loại, tầng, mã cấu kiện (Mark), hai góc đối diện theo mm nguyên và thể tích gốc (Volume) từ Revit. Hộp bao riêng lẻ chưa chứng minh hình dạng thật. Kiểm bê tông theo m³, mặt tiếp xúc và ván khuôn theo m².
- Ghép mỗi Mark với một dòng tiến độ có mã công tác trong WBS, mã bảng khối lượng (BOQ), ngày hoàn thành và đơn giá bê tông và đơn giá cốp pha, tính bằng VND. Vẫn cần kế hoạch và ngày chốt khi chỉ hỏi khối lượng. Nếu chưa có bản chốt trước, truyền `baseline=[]`.

Khi chưa rõ bản trích, thiếu dữ liệu bắt buộc hoặc Hub chưa bật bộ kiểm, `work_route` trả `needs_input` và để trống cả hai danh sách công cụ. Nếu nêu cả bản trích và mô hình đang mở hoặc báo sai lần sửa, kết quả là `clarify`. Khi thiếu lệnh xác minh đích, dừng tại RevitBridge. Yêu cầu bóc riêng thép, tạo cấu kiện, kiểm tường hay xử lý mô hình IFC đi theo tuyến riêng. Bộ kiểm BTCT chỉ đọc và để người phụ trách rà kết quả.

## Phối hợp kiểm tra công tác xây tường

Ví dụ “Tôi là QS, kiểm tổng tiền, dự báo và bàn giao từ bản trích công tác xây tường”. Khi không nêu Revit, AI chọn [`wall_lot_review`](wall-lot.md) cho bản trích liên ngành. Nếu chưa rõ nguồn thì hỏi lại. Yêu cầu chỉ bóc khối lượng tường từ bảng số đo vẫn dùng `qs_wall_boq`.

### Đối chiếu công tác xây tường 4D/5D từ Revit

4D liên kết tường với tiến độ, 5D liên kết khối lượng với chi phí. Với vai trò QS (kỹ sư khối lượng), thử hai cách giao việc sau.

| Yêu cầu | Bước đầu tiên |
|---|---|
| “Tôi là QS, đối chiếu công tác xây tường 4D/5D từ bản trích Revit” | Hub đề nghị riêng `revit_wall_lot_review` theo hướng dẫn `wall-lot-review`. Danh sách `client_tools` trả về rỗng, kể cả khi có RevitBridge. Nếu Hub thiếu bộ kiểm này, kết quả là `unavailable` và không đề nghị công cụ thay thế. |
| “Đối chiếu công tác xây tường 4D/5D trên Revit đang mở” | Theo `live-revit`, ưu tiên RevitBridge để xác minh phiên và đọc đúng các ID tường được giao. Chỉ sau khi có đủ bản trích mới dùng `revit_wall_lot_review` trong Hub. Nếu chưa bật bộ kiểm lô, dừng ở bước đọc. |
| “Tôi là QS, đối chiếu công tác xây tường có cửa và lỗ mở 4D/5D từ bản trích Revit” | Hub đề nghị riêng `revit_opening_lot_review` theo `wall-lot-review`. Giữ nguyên bản trích và tài liệu gốc. |
| “Đối chiếu công tác xây tường có cửa 4D/5D trên Revit đang mở” | Khi Hub có `revit_opening_lot_review`, ưu tiên RevitBridge theo `live-revit`. Ghim đúng phiên, xác minh tài liệu và đọc dữ liệu được giao trước. Chỉ dùng bộ kiểm trong Hub khi đủ bản trích. |

Với mô hình đang mở, liệt kê đích bằng `revit_list_available_targets`. Dùng `revit_switch_target` khi cần và có quyền, kiểm kết nối bằng `revit_health` nếu có. Đối chiếu `revit_get_current_target` và `revit_get_document_state` với mã tiến trình (PID), giờ mở và mã tài liệu. Khi thiếu lệnh chọn đích, chỉ dùng phiên đã ghim đúng. Nếu thiếu lệnh xác minh đích, dừng tại cầu nối đó.

Thực hiện các bước đọc trong `client_tools` trước khi dùng bộ kiểm lô trong `tools`. Đọc chi tiết từng tường bằng `revit_get_element_details`, bề dày đúng loại bằng `revit_get_type_parameters` và tham số từng tường bằng `revit_get_element_parameters` nếu có. Kiểm lại tài liệu và lần sửa trước khi ghép các lần đọc. Danh sách công cụ gợi ý không chứng minh đã có đủ số đo.

Trước khi kiểm lô, chọn cách đối chiếu theo hình học từng tường.

- **Tường đặc.** Các cụm “tường đặc” và “không có lỗ mở” giữ tuyến `revit_wall_lot_review`. Xác nhận từng tường không có lỗ mở, kể cả khi danh sách lỗ trống.
- **Cửa đi hoặc lỗ mở chữ nhật xuyên tường.** Với `revit_opening_lot_review`, ghép ID phần tử chèn (`insert_id`) với ID tường chủ (`host_id`) trong `inserts`. Đọc chiều rộng, chiều cao và tọa độ góc dưới trái của **ô cắt thật** theo mm nguyên. Đo x từ đầu trục theo chiều trục tường và y từ chân tường lên. Không dùng kích thước cánh cửa danh nghĩa. Kiểm cả các ô cắt mà quy tắc trừ lỗ của BOQ cho phép giữ lại khi tính khối lượng.

Ở cả hai tuyến, lấy trực tiếp diện tích (Area), thể tích (Volume) và đơn vị tương ứng theo ID từng tường, độc lập với phép tính từ kích thước. Kiểm mã và phiên bản của từng tài liệu nguồn, liên kết tường với công việc trong cơ cấu phân rã công việc (WBS), mã trong bảng khối lượng (BOQ), hồ sơ bảo đảm chất lượng (QA) và đơn giá tính bằng VND của cùng lô và cùng ngày chốt số liệu. Không tự suy số đo, mã hoặc giá còn thiếu.

`work_route` trả `needs_input` nếu chưa xác định được bản trích, chưa được bàn giao, đã báo thiếu dữ liệu, có tường cong hoặc lỗ bất quy tắc. Nếu Hub thiếu `revit_opening_lot_review` cho lô có cửa hoặc lỗ mở, cũng dừng ở `needs_input`, để trống cả `client_tools` và `tools`. Không chuyển sang bộ kiểm tường đặc hay bỏ qua bước đối chiếu Revit. Nếu nêu cả hai nguồn hoặc báo nhầm tài liệu, kết quả là `clarify`. Dừng khi thiếu quyền hoặc chưa rõ kết quả. `work_route` chỉ hướng dẫn. Hai bộ kiểm chỉ đọc dữ liệu được cung cấp.

## Cách gọi từ ứng dụng AI

Ứng dụng truyền đủ ba trường. `role_id` là mã đã xác định trong cuộc trò chuyện, để trống khi cần nhận diện từ lời giới thiệu. `client_tools` lấy từ danh mục công cụ bên ngoài Hub mà ứng dụng thực sự nhìn thấy. Dùng mảng rỗng khi chưa biết. Không yêu cầu nhân viên nhập tên công cụ.

Lời giới thiệu rõ ràng ở lượt hiện tại được ưu tiên hơn vai trò lưu từ ca trước. Nếu người dùng kiêm hai vị trí hoặc chỉ nói “Tôi làm BIM”, hỏi vị trí cần dùng cho lần bàn giao này. Nếu chỉ nhận thêm nhiệm vụ như bóc khối lượng, giữ nguyên vị trí đã xác định. Khi kiểm IFC đã xuất từ Revit hay DXF đã xuất từ AutoCAD, làm việc trên bản trích được giao và giữ nguyên tài liệu gốc.

```json
{
  "statement": "Tôi là QS, hôm nay cần bóc khối lượng tường xây từ bảng Excel đã trích.",
  "role_id": "",
  "client_tools": []
}
```

Với cấu hình có công cụ bảng tính, kết quả chọn `vn-quantity-surveyor` và đề nghị `qto_extract`, `qto_map_boq`, sau đó đọc báo cáo. Cần kiểm tra đúng nguồn đã đăng ký trong dự án, phạm vi, quy tắc đo và ánh xạ mã trước khi tính. Hai công cụ này xử lý số lượng đã đo sẵn. Muốn xác minh hình học trong DWG hoặc Revit, nêu rõ tài liệu đang mở.

| Trường kết quả | Cách dùng |
|---|---|
| `status` | `ready` khi có thể bắt đầu bước hướng dẫn, `clarify` khi cần phân biệt vai trò hoặc nguồn, `needs_input` khi còn thiếu hồ sơ, `unavailable` khi thiếu công cụ |
| `role_id`, `role`, `candidates` | Vai trò được chọn hoặc các vị trí có khả năng phù hợp |
| `intent`, `provider`, `skills` | Công việc, cầu nối ưu tiên và thứ tự đọc hướng dẫn |
| `client_tools`, `tools` | Lệnh của cầu nối mà máy khách đã khai báo và công cụ của Hub. Khi làm trên tài liệu đang mở, xác minh đích và đọc bằng cầu nối trước khi kiểm bản trích trong Hub |
| `reason`, `next_step`, `question` | Nêu việc đầu tiên và lý do. Chỉ hỏi câu còn thiếu, không lặp thông tin đã biết |

## Các tình huống thường gặp

- **“Tôi là BIM Modeler mới nhận việc.”** Chọn `bim_modeler_step` từ bước `handover`, với danh mục thực có và `evidence` trống khi chưa kiểm hồ sơ.
- **“Tôi làm BIM.”** Hỏi sản phẩm cần giao để phân biệt dựng hình, điều phối và quản lý thông tin.
- **“Tôi là QA/QC, kiểm tra sổ nghiệm thu CSV.”** Chọn `records_check`. Đối chiếu mẫu sổ, ngày chốt và việc còn chờ. Không ký nghiệm thu.
- **“Tôi là kỹ sư tiến độ, tính đường găng từ P6.”** Yêu cầu xuất CSV hoặc XLSX rồi dùng `schedule_import` và `schedule_cpm` khi đủ dữ liệu.
- **“Tiếp tục công việc hôm qua.”** Giữ vai trò hiện tại. Khi chưa rõ vai trò, chỉ suy ra nếu dự án có đúng một vai trò đã lưu. Trường hợp khác hỏi lại vị trí. Gọi riêng `project_resume` rồi kiểm tra nguồn và phiên bản trước khi làm tiếp.

## Bản vẽ đang mở

```json
{
  "statement": "Rà lớp bản vẽ DWG đang mở",
  "role_id": "vn-bim-modeler",
  "client_tools": [
    "dwg_list_available_targets",
    "dwg_get_current_target",
    "dwg_get_drawing_info",
    "dwg_list_layers"
  ]
}
```

AI ưu tiên AutoCADBridge khi nhận diện đủ lệnh xác minh đích. Với máy khách chỉ đọc, dùng kết nối đã ghim. Kiểm đúng PID, giờ mở, mã tài liệu rồi đọc lớp theo skill `live-autocad`. Chỉ chuyển dữ liệu đã trích sang `cad_review_layers` khi có quy tắc dự án. RevitBridge dùng quy trình tương tự với `live-revit` và `revit_review_parameters`. Tên dạng `mcp__AutoCADBridge__dwg_get_drawing_info` cũng được nhận diện.

## Kiểm tra tham số, đo bóc tường và đối chiếu đường bao chữ nhật

Với vai trò đã xác định, chẳng hạn `vn-bim-modeler`, bộ định tuyến chọn cách kiểm theo yêu cầu và nguồn dữ liệu.

| Yêu cầu | Bước đề nghị khi đủ công cụ |
|---|---|
| Kiểm tra tham số tường từ bản trích Revit | Xác minh nguồn, lần sửa và quy tắc dự án. Dùng `revit_review_parameters` trong Hub rồi đọc kết quả bằng `read_report`. Giữ nguyên mô hình. |
| Kiểm tra tham số tường Revit đang mở | Xác minh đích bằng RevitBridge. Đọc các phần tử đã chọn bằng `revit_get_selected_elements` rồi lấy tham số của đúng các ID đó bằng `revit_get_element_parameters`. Sau khi có bản trích mới đối chiếu trong Hub. |
| Đo kích thước, độ dày hoặc thể tích tường Revit | Dùng [`revit_check_wall`](verify-revit.md). Nếu cần đọc từ mô hình đang mở, lấy chi tiết tường và tham số loại bằng `revit_get_element_details` và `revit_get_type_parameters`. |
| Kiểm tra hình chữ nhật CAD đang mở | Ưu tiên AutoCADBridge như khi nói AutoCAD hoặc DWG. Xác minh bản vẽ, dùng `dwg_query_entities` để trích bốn cạnh rồi đối chiếu bằng [`cad_check_rectangle`](verify-cad.md). |

Với “Kiểm tra bản trích FM” hoặc “Đối chiếu bản trích COBie”, Hub đề nghị [rà hai nguồn đã đăng ký](handover.md) bằng `bim_handover` rồi `read_report`. Thiếu nguồn thì hỏi về bản trích và yêu cầu của bên nhận. Khi câu giao việc có cả kiểm tài sản và đối soát biên nhận CDE, hỏi chọn việc đầu tiên. Thiếu `package_id` thì giữ chờ. Có gói nháp vẫn cần người kiểm trước khi giao.

Với “Đối soát biên nhận từ bản chụp CDE” và vai trò quản lý BIM, Hub đề nghị [kiểm bản trích](cde-snapshot.md) bằng `cde_reconcile_delivery` rồi `read_report`. Thiếu bản chụp thì hỏi nguồn trước. Khi yêu cầu báo mất kết nối hoặc bị từ chối quyền, dừng giao dịch. Không đổi mã thao tác để gửi lại.

Khi có nhiều nguồn, hỏi người dùng muốn kiểm nguồn nào trước. Nếu yêu cầu làm ngoại tuyến mà chưa có bản trích, hỏi bản trích và lần sửa. Nếu thiếu bộ kiểm tra tương ứng, Hub trả `unavailable` cho bản trích. Với tài liệu đang mở, vẫn có thể đề nghị các lệnh đọc hiện có sau khi xác minh đích. Nếu thấy cầu nối nhưng thiếu lệnh xác minh đích, dừng tại cầu nối đó.

Trong `mock_mode`, bài tập chỉ dùng dữ liệu giả và nhật ký thuộc kho mô phỏng. Trong các chế độ khác, `work_route` chỉ đề nghị bước làm việc, không kết nối ứng dụng, ghi nhật ký, cấp quyền hay sửa bản vẽ. Danh mục do máy khách truyền là gợi ý cần xác minh. Dừng khi bị từ chối quyền, chưa xác định tài liệu hoặc chưa rõ kết quả. Không tự chuyển cầu nối giữa một giao dịch.
