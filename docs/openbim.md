# Phụ lục kỹ thuật · Kiểm định và điều phối OpenBIM

**Mục tiêu triển khai** — Một kỹ sư nhận hai mô hình, một bộ IDS và bảng tiến độ. Họ cần biết những phần tử nào thiếu dữ liệu, cặp nào va chạm, bao nhiêu khối lượng chưa gắn công việc và bằng chứng nào đủ để mở issue. Các phép kiểm tra trên tệp được thiết kế để chạy trong tiến trình nền độc lập với Autodesk. Đồng bộ CDE cần kết nối và quyền riêng.

Phụ lục mô tả thiết kế đích và ca nghiệm thu dự kiến. Xem [bộ xử lý tệp v0.2.0](file-workers.md) để chạy phần đã triển khai. Trong bản cục bộ, `read_only` giữ kết quả phân tích trong kho dự án trên đĩa. Để tạo BCF hay bản sao mô hình, dùng `plan_actions` → duyệt → `execute_plan`. Chế độ `mock_mode` dùng cho bài tập và kiểm tra mô phỏng. Tại v0.17.0 đã có [kết quả kiểm IFC, IDS và BCF](acceptance.md), [liên kết hai kỳ 4D/5D](link-4d5d.md), [đối soát bản chụp CDE](cde-snapshot.md) và [kiểm bàn giao thiết bị](handover.md) trên mẫu. Tích hợp trực tiếp với CDE, hệ FM và trình xem BCF còn cần môi trường thử riêng.

## Đọc báo cáo lớn trong bản cục bộ

`ifc_index`, `ifc_validate_ids`, `bim_check_classification` và `qto_diff` đếm toàn phạm vi. Mỗi báo cáo giữ các dòng đầu đến khi đủ **25.000 dòng hoặc 16 MiB** dữ liệu JSON UTF-8, tùy giới hạn nào đến trước. Kích thước tệp SQLite còn gồm chỉ mục và chi phí lưu trữ. Chương trình ghi theo lô 256 dòng vào bảng tạm để hàng đợi vẫn cập nhật được trạng thái trong lúc quét. Sau khi quét xong, báo cáo và tệp kết quả đi kèm được lưu trong cùng giao dịch.

Gọi `read_report` với `report_id`, `cursor=null` và `limit=100`. Dùng `next_cursor` làm `cursor` của lượt sau đến khi nhận `null`. Một trang có thể ngắn hơn 100 dòng. Từ 0.36.0, mỗi trang và `job_status` đều nêu `truncated` (có lược bớt dữ liệu hay tệp kết quả), kể cả khi `next_cursor=null`. Trước khi có báo cáo, ba trường của tác vụ đều bằng `null`. Đọc `report_count` là số dòng bằng chứng đã phát hiện và `stored_count` là số dòng có thể đọc. Nếu tệp chỉ mục hoặc bảng chênh lệch vượt 32 MiB, `index_id` hoặc `delta_id` tương ứng trả `null` dù các số đếm vẫn còn.

Mọi báo cáo mới đều có dấu xác nhận lưu cùng các dòng trong một giao dịch, kể cả báo cáo ngắn hoặc rỗng. Dấu vẫn còn khi tác vụ hết hạn hoặc người dùng đổi chế độ. Nếu chỉ thiếu tệp đi kèm, `truncated=true` dù hai số đếm bằng nhau. Khi dấu trong kho xác nhận các dòng đều đủ, vẫn có thể dùng các dòng đó để lập BCF.

Với báo cáo cũ thiếu dấu xác nhận, kết quả tác vụ chỉ có thể chứng minh có phần bị lược hoặc thiếu tệp. Phải đúng mã báo cáo, đúng chế độ, tác vụ đã hoàn tất và còn hạn 24 giờ. Ví dụ, nếu tác vụ ghi nhận đã lưu 25.000 trong 30.000 dòng thì hai lệnh cùng trả `truncated=true`, `report_count=30000` và `stored_count=25000`. Nếu chỉ còn cờ cắt thì `report_count=null`.

Nếu tác vụ hết hạn, khác chế độ, số liệu mâu thuẫn hoặc chỉ có hai số đếm bằng nhau, kho thiếu dấu trả `truncated=null` và `report_count=null` ngay cả khi chỉ lưu 100 dòng. Có thể xem từng trang và số dòng lưu `stored_count`. Không dùng các dòng chưa có dấu xác nhận làm báo cáo đầy đủ. Lệnh `bcf_propose_topics` sẽ dừng. Chạy lại từ nguồn trên bản sao IFC theo tầng hoặc bộ môn trước khi lập BCF.

Để kiểm đủ, làm theo `scope_hint`. Có thể chia IDS theo nhóm yêu cầu, hoặc xuất lại IFC theo tầng hay bộ môn, giữ quan hệ và GlobalId. Khi so hai lần sửa phải xuất cùng phạm vi. Không cắt tệp STEP theo số dòng. Báo cáo thiếu dòng không dùng để tạo BCF. Khi gộp các lần chạy, kiểm phần tử trùng giữa các phạm vi.

Đã kiểm đủ 20.001 tường IFC4 tổng hợp với ba phép kiểm chỉ mục, phân loại và IDS. Ngoài bài kiểm tự động mô phỏng đầu ra thư viện, hai ca tải trên tệp IFC4 tự tạo đã chạy trực tiếp và qua hàng đợi với IfcOpenShell và IfcTester 0.8.5. Ca 20.001 tường × 25 yêu cầu IDS đếm đủ 500.025 lỗi. Ca lập chỉ mục 400.000 tường đếm đủ 400.000 cảnh báo thiếu quan hệ chứa và trả `index_id=null`. Với mỗi ca, nội dung 25.000 dòng lưu trên 250 trang giống nhau giữa hai cách chạy.

Tệp IFC-SPF tối đa 32 MiB và IDS tối đa 2 MiB. Trần báo cáo không giới hạn bộ nhớ của thư viện đọc mô hình và kiểm IDS. Đỉnh bộ nhớ vật lý của tiến trình chạy trực tiếp lần lượt khoảng 375 MiB và 535 MiB trên máy thử. Chưa đo trên mô hình dự án thực tế.

`qto_diff` dùng giá trị thập phân từ số đo IFC đã đọc, so chênh lệch tuyệt đối theo từng đại lượng. Chỉ đánh dấu thay đổi khi vượt ngưỡng. Với ngưỡng 0,1 m², cả 1,1 → 1,2 và 1,2 → 1,3 m² đều nằm trong ngưỡng.

## A. Nhập mô hình và lập chỉ mục

1. **Cố định đầu vào.** Lưu bản chụp theo dự án, mã bộ môn, mã mô hình ổn định, revision và SHA-256 của nội dung. Ghi kèm phiên bản engine, bộ quy tắc, cấu hình hình học, mã hệ tọa độ và phép biến đổi. Giới hạn số mục, kích thước giải nén, độ sâu và thời gian xử lý ZIP. Từ chối đường dẫn thoát thư mục, liên kết giả, mục trùng tên và tệp mã hóa chưa có chính sách. Với XML, tắt DTD, thực thể ngoài và truy xuất mạng. Chỉ nạp XSD cục bộ đã kiểm tra checksum.
2. **Xác định schema.** Đọc nguyên văn `FILE_SCHEMA` của IFC-SPF, đối chiếu với schema mà bản dựng IfcOpenShell thực sự nạp. Lưu riêng họ schema và mã phát hành chính xác. Nếu không hỗ trợ phiên bản thì dừng bước phụ thuộc và liệt kê khả năng hiện có. Chạy kiểm tra cú pháp, thuộc tính bắt buộc, tham chiếu và quy tắc EXPRESS theo cấu hình. Ghi rõ bước nào đã bỏ qua. Xem [IfcOpenShell](https://docs.ifcopenshell.org/ifcopenshell.html) và [ifcopenshell.validate](https://docs.ifcopenshell.org/autoapi/ifcopenshell/validate/index.html).
3. **Định danh.** Với đối tượng có `GlobalId`, khóa so sánh liên phiên bản là bộ `(project_id, model_id, GlobalId)`. Bản ghi quan sát thêm `revision_hash`. Cô lập GUID trùng trong cùng mô hình. STEP ID như `#125` chỉ dùng tra ngược trong chính bản chụp. Với thực thể không có trường GUID, lưu quan hệ tới đối tượng gốc và đường dẫn thuộc tính. Nếu trường GUID bắt buộc bị thiếu, ghi lỗi mô hình. Khi exporter đổi GUID, đưa ứng viên ghép theo loại, vị trí, kích thước và mã tài sản vào danh sách chờ xác nhận.
4. **Đơn vị và tọa độ.** Ưu tiên đơn vị tường minh trên đại lượng, sau đó tra đơn vị dự án theo loại chiều dài, diện tích hoặc thể tích. Lưu giá trị gốc, đơn vị, hệ số đổi và giá trị SI. Không suy diện tích luôn dùng mm² chỉ vì chiều dài dùng mm. Ghi nhận chuỗi placement, hệ tọa độ bản đồ, cao độ chuẩn, phép xoay và điểm gốc tạm. Kiểm tra điểm khống chế trước khi ghép mô hình. Nếu thiếu phép biến đổi đáng tin cậy, dừng so sánh liên mô hình, vẫn cho phép kiểm tra thuộc tính nội bộ. Xem [đơn vị IFC](https://docs.ifcopenshell.org/autoapi/ifcopenshell/util/unit/index.html) và [định vị địa lý](https://docs.ifcopenshell.org/autoapi/ifcopenshell/util/geolocation/index.html).
5. **Tách dữ liệu theo nhu cầu.** Chỉ mục thuộc tính chứa lớp IFC, type, tầng, hệ thống, quan hệ, phân loại, Pset, Qto và nguồn từng giá trị. Chỉ tạo lưới tam giác cho phạm vi cần hình học. [Geometry iterator](https://docs.ifcopenshell.org/ifcopenshell-python/geometry_processing.html) hỗ trợ xử lý theo lô và tái sử dụng hình học. Đặt hạn mức RAM cho cả tiến trình đọc IFC và bộ nhớ native. Iterator hình học không bảo đảm toàn bộ mô hình được đọc theo luồng. Không chia tệp STEP theo số dòng vì các thực thể tham chiếu chéo.

### Ma trận thử nghiệm theo phiên bản

| Mã đầu vào | Ca đọc và ghi trên bản sao | Ca cần chặn hoặc kiểm tra thủ công |
|---|---|---|
| `IFC2X3` | Nhà nhỏ, tầng, quan hệ type, đơn vị mm, cập nhật Pset và mở lại | Thiếu tham chiếu vị trí khi ghép với mô hình hạ tầng |
| `IFC4` | Tường có lỗ mở, Qto gross/net, liên kết phân loại, thêm thuộc tính rồi kiểm lại | Hạ phiên bản làm mất lớp hay thay đổi hình học |
| `IFC4X3_ADD2` | Công trình tuyến, vị trí theo tuyến, quan hệ không gian, đọc và ghi lại metadata | Worker đọc được dữ liệu nhưng thiếu hỗ trợ dựng hình cho kiểu placement cụ thể |

Mỗi bản phát hành công bố riêng khả năng đọc, ghi, dựng hình, kiểm IDS và chuyển phiên bản theo từng ô đã thử. Với [IfcPatch Migrate](https://docs.ifcopenshell.org/autoapi/ifcpatch/recipes/Migrate/index.html), tạo tệp mới, mở lại và so sánh số đối tượng theo lớp, GUID, quan hệ, thuộc tính, phạm vi hình học, Qto và kết quả IDS. Báo cáo mất dữ liệu phải liệt kê lớp bị thay bằng proxy, đại lượng sai lệch và tham chiếu gãy. Chặn phát hành khi mất thông tin bắt buộc. Giữ bản gốc và bảng đối chiếu để khôi phục.

## B. IDS và kiểm tra phân loại

Áp dụng [IDS 1.0 của buildingSMART](https://github.com/buildingSMART/IDS/releases/tag/v1.0.0). [XSD 1.0](https://github.com/buildingSMART/Standards-builds/blob/main/IDS/1.0/ids.xsd) quy định ba giá trị `IFC2X3`, `IFC4`, `IFC4X3_ADD2` trong danh sách `ifcVersion`. Không tự đổi tên một bản thử nghiệm IFC4.3 thành ADD2 để chạy kiểm tra.

1. Thẩm định IDS bằng XSD, sau đó kiểm tra ngữ nghĩa. Ràng buộc không hợp lệ là lỗi bộ quy tắc. Mỗi specification có khóa nội bộ gồm hash IDS và vị trí trong tài liệu, kèm `identifier` nếu có.
2. Lọc theo schema và xác định tập áp dụng trước khi kiểm yêu cầu. Chạy [IfcTester](https://docs.ifcopenshell.org/ifctester.html) trên bản chụp, lưu kết quả theo từng facet gồm Entity, Attribute, Classification, Property, Material và PartOf. Phân biệt số phần tử thuộc phạm vi với số lần vi phạm.
3. Giữ đúng [ngữ nghĩa số lượng của IDS](https://github.com/buildingSMART/IDS/blob/development/Documentation/UserManual/specifications.md). Khi tập áp dụng rỗng, specification bắt buộc bị lỗi, specification tùy chọn thỏa điều kiện với độ phủ bằng 0. Khi specification cấm có phần tử khớp, ghi lỗi ngay ở bước chọn đối tượng. Không gộp các trường hợp này với sai phiên bản IFC hoặc engine thiếu tính năng.
4. Với OmniClass và Uniclass, ghi hệ thống, bảng, phiên bản, mã và nguồn gán trên type hoặc occurrence. Tách kiểm tra khớp IDS khỏi kiểm tra mã còn hiệu lực trong từ điển đã cấp quyền. Báo riêng thiếu mã, sai hệ, mã hết hiệu lực và thiếu từ điển. Dùng bảng chuyển mã có phiên bản và người duyệt cho quan hệ nhiều–nhiều.
5. Mỗi lỗi lưu đối tượng, đường dẫn tới thuộc tính gốc, điều kiện mong đợi, giá trị quan sát, bằng chứng và người phụ trách theo BEP. Các phép tính tổng, khoảng cách, hình học và tra cứu nguồn ngoài chạy thành bước riêng. Một lần chạy IDS thành công vẫn có thể phát hiện hàng nghìn vi phạm.

**Ví dụ nghiệm thu** — Ba tường thuộc phạm vi. Hai tường có `Pset_WallCommon.FireRating` theo tập giá trị của dự án. Tường thứ ba thiếu thuộc tính và thiếu phân loại. Báo cáo ghi ba phần tử đã kiểm, một phần tử vi phạm và hai lỗi. Đổi mô hình sang schema ngoài danh sách áp dụng phải cho trạng thái chưa kiểm, kèm lý do.

## C. Từ va chạm đến BCF

### Phát hiện và phân nhóm

Mỗi quy tắc xác định tập A, tập B, thứ tự ưu tiên, dung sai, khoảng hở, ngoại lệ đã duyệt và người xử lý. Ví dụ thử nghiệm dùng dầm kết cấu với ống MEP, dung sai xuyên 2 mm và khoảng hở 50 mm. Đây là dữ liệu kiểm thử. Công trình thực tế lấy ngưỡng từ yêu cầu dự án.

| Bước | Cách triển khai | Trường hợp cần giữ lại trong báo cáo |
|---|---|---|
| Lọc thô | Dựng cây BVH hoặc chỉ mục hộp bao trong hệ tọa độ chung. Mở rộng hộp theo khoảng hở lớn nhất. Nếu chia ô, xét cả phần tử vắt qua biên | Phần tử không dựng được hình, hệ tọa độ chưa xác nhận |
| Va chạm cứng | Kiểm tra giao khối bằng `clash_intersection_many`. Phân biệt xuyên, nằm trong và chạm mặt | Hai lưới hở có thể chỉ trả va chạm bề mặt, khoảng cách bằng 0. Đánh dấu cần xem lại |
| Chạm mặt và khoảng hở | Dùng `clash_collision_many` khi quy tắc xét tiếp xúc, `clash_clearance_many` khi xét khoảng cách. Chọn `check_all=True` nếu cần trị số xấu nhất trong các hàm hỗ trợ | Tách vùng bảo trì có hướng của thiết bị khỏi khoảng đệm đều quanh thiết bị |
| Tổng hợp | Loại cặp tự so sánh và cặp lặp giữa các ô. Gom theo bộ môn, tầng, hệ thống và cụm gần nhau, giữ liên kết tới từng cặp | Chỉ loại va chạm với lỗ chờ đã đối chiếu đúng quan hệ, kích thước và revision |

[Geometry tree của IfcOpenShell](https://docs.ifcopenshell.org/ifcopenshell-python/geometry_tree.html) dùng mét cho các khoảng cách này. Chuyển 2 mm thành `0.002` và 50 mm thành `0.05` đúng một lần tại adapter. Lưu điểm chứng cứ, đơn vị, kiểu va chạm, cấu hình chia lưới và sai số. Khi cặp vừa xuyên vừa thiếu khoảng hở, ưu tiên va chạm cứng trong số đếm tổng, giữ cả hai quan sát.

### Định danh và đồng bộ

- **Theo dõi liên phiên bản.** Khóa ổn định gồm dự án, mã quy tắc và hai khóa đối tượng. Sắp xếp cặp với quy tắc đối xứng, giữ vai trò A/B với quy tắc có hướng. Nếu một cặp có nhiều vùng giao, thêm định danh vùng được đối chiếu qua các lần chạy. Lưu revision và phiên bản quy tắc ở quan sát riêng. Khi đổi ngưỡng hoặc phạm vi, yêu cầu xác nhận trước khi kết luận lỗi đã hết.
- **Trao đổi tệp.** Chọn [BCF-XML 3.0](https://github.com/buildingSMART/BCF-XML/blob/release_3_0/Documentation/README.md) làm đích ban đầu. Gói ZIP đuôi `.bcf` chứa `bcf.version`, `extensions.xml`, thư mục UUID chữ thường cho từng topic và `markup.bcf`. Thêm viewpoint `.bcfv` với camera, phần tử chọn theo IFC GUID, ảnh PNG nếu có. Chuyển từ gốc tạm về hệ tọa độ mà bên nhận đã thống nhất. Lỗi thuộc tính không có hình vẫn có thể có topic. Kiểm XSD, mở lại gói và thử trong trình xem độc lập. Với 2.1, dùng bộ đọc/ghi và mẫu kiểm riêng.
- **Gửi CDE.** Với [BCF-API 3.0](https://github.com/buildingSMART/BCF-API/blob/release_3_0/README.md), tra phiên bản, project, các giá trị hợp lệ, quyền mặc định và quyền riêng từng topic. Lưu ánh xạ khóa nội bộ ↔ UUID của topic ↔ mã hiển thị do máy chủ cấp. Chỉ gửi thao tác đã duyệt qua hàng đợi có nhật ký. Nếu mất phản hồi lúc tạo, tra lại UUID trước khi gửi lại. Nếu không xác định được kết quả, chuyển sang đối soát thủ công.
- **Cập nhật và đóng.** Đọc lại phiên bản từ xa, dùng điều kiện phiên bản nếu nhà cung cấp hỗ trợ. Khi có sửa đồng thời, giữ cả hai bản để hợp nhất. Thêm viewpoint mới cho bằng chứng mới. Đề xuất đóng khi lần chạy hoàn chỉnh trên đúng phạm vi cho thấy lỗi đã hết và người phụ trách đã xác nhận. Không tự đóng khi mất mô hình liên kết, lỗi dựng hình, đổi GUID hoặc hủy job. Khi cần hoàn tác trên CDE, lập kế hoạch thay đổi trạng thái hoặc thêm bản đính chính, giữ lịch sử.

## D. BEP và kiểm soát CDE

[Phần đã thử trên máy chủ cục bộ](cde-snapshot.md) giới hạn ở đọc và đối soát. Các bước ghi bên dưới là quy trình dự kiến.

Tách **trạng thái của container**, **mã mục đích sử dụng**, **revision**, **phân loại** và **trạng thái issue**. Theo [UK BIM Framework, hướng dẫn về CDE](https://ukbimframework.org/wp-content/uploads/2021/02/Guidance-Part-C_Facilitating-the-common-data-environment-workflow-and-technical-solutions_Edition-2.pdf), cấu hình quy trình theo dự án. [Hướng dẫn khái niệm](https://ukbimframework.org/wp-content/uploads/2019/10/Information-Management-according-to-BS-EN-ISO-19650_-Guidance-Part-1_Concepts_2ndEdition.pdf#page=25) mô tả việc lưu vết xuyên suốt. Kết quả tự động chỉ phản ánh các yêu cầu đã mã hóa. Việc đánh giá toàn bộ ISO 19650 còn cần hồ sơ quy trình và người có thẩm quyền.

| Mốc | Điều kiện đề xuất | Bằng chứng lưu |
|---|---|---|
| WIP → Shared | ID container duy nhất, tên và metadata khớp BEP, hoàn tất kiểm tra nội bộ, đủ thông tin theo mốc | Revision, hash, báo cáo, ngoại lệ có hạn và người duyệt |
| Shared → Published | Phiên bản được xem xét đúng với phiên bản xin phát hành, đủ chấp thuận theo hợp đồng, không còn lỗi chặn | Quyết định, người ký, mục đích, thời điểm và mã giao nhận |
| Trả lại WIP | Ghi lý do và tạo revision sửa đổi | Liên kết tới bản bị trả lại, bảo toàn bản đã phát hành |
| Archived | Lưu lịch sử giao dịch và bản chụp theo chính sách lưu trữ tại từng mốc | Bản ghi bất biến, quyền truy cập và căn cứ phục hồi |

Trong BEP, quản lý phiên bản biểu thức đặt tên, số trường, dấu phân cách và bảng mã do dự án chọn. Ma trận trách nhiệm nên có một dòng cho mỗi tổ hợp **mốc × loại đối tượng × mục đích sử dụng**. Ghi bên tạo, bên kiểm, bên chấp thuận, yêu cầu hình học, thuộc tính, tài liệu và phép kiểm tương ứng. Nếu dự án dùng LOD, lưu cả hệ quy chiếu và phiên bản. Chỉ số LOD đơn lẻ không đủ để suy ra yêu cầu thông tin LOIN.

## E. Liên kết 4D, 5D và bàn giao

### Từ đối tượng đến công việc và chi phí

Lưu các quan hệ nhiều–nhiều trong bảng tách rời theo revision. Một bảng nối đối tượng với công việc, vai trò và phiên bản lịch. Bảng khác nối đối tượng với dòng BOQ, cơ sở đo, đại lượng, đơn vị, tỷ lệ phân bổ và nguồn. Chỉ nối hai bảng qua quy tắc phân bổ cụ thể để tránh nhân bản khối lượng.

- **4D.** Phân biệt nút tổng hợp WBS với hoạt động thi công. Giữ ID công việc, lịch, múi giờ, ngày chốt dữ liệu và baseline. Khi ghi lại IFC, công tác tạo ra cấu kiện dùng [IfcRelAssignsToProduct](https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/sequence/assign_product/index.html). Công tác tiêu thụ hoặc tác động lên cấu kiện hiện hữu dùng [IfcRelAssignsToProcess](https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/sequence/assign_process/index.html).
- **5D.** Theo quy tắc đo của hợp đồng, chọn Qto đã kiểm chứng hoặc phép đo hình học đã xác nhận. Lưu nguồn, đơn vị, quy tắc khấu trừ lỗ mở và mức làm tròn. Không cộng đồng thời gross và net, phần tử cha và các bộ phận con cho cùng cơ sở đo. Ghi riêng phần chưa ánh xạ. Khi mô hình yêu cầu `IfcCostItem`, kiểm lại [liên kết đại lượng với dòng chi phí](https://docs.ifcopenshell.org/autoapi/ifcopenshell/api/cost/assign_cost_item_quantity/index.html) sau khi mở lại.
- **Đối soát.** Với từng đại lượng cần phân bổ hết, tổng trọng số bằng 1 trong sai số đã cấu hình. Tách khối lượng thay đổi do thêm, xóa, sửa hình, đổi quy tắc hoặc đổi ánh xạ. Dùng số thập phân cho tiền, khóa tiền tệ, vùng, thời điểm và phiên bản đơn giá. Giá thiếu để trạng thái chưa tính.

**Ca kiểm thử** — Sàn có 12 m³ bê tông, gắn hai công việc theo tỷ lệ 25% và 75%. Một dòng BOQ bê tông nhận 3 và 9 m³, tổng 12 m³. Dòng ván khuôn đo bằng m² có cơ sở đo độc lập. Nếu chỉ nối theo GUID rồi cộng, hai công việc sẽ làm tổng bê tông tăng sai lên 24 m³.

### COBie và vận hành

Đã thử [bảy bảng CS-FM-1](handover.md) và nhập ngược sổ giả lập. Cam kết theo từng phiên bản của tiêu chuẩn và yêu cầu chủ đầu tư còn cần kiểm riêng.

Chọn đúng phiên bản theo hợp đồng. Với [COBie V3 của NIBS](https://nibs.org/nbims/v3/cobie/), tách từng cơ sở, kiểm tra các bảng cần giao và quan hệ giữa Facility, Level, Space, Type, Component, System và Document. Xác nhận khóa bắt buộc, khóa ngoại, danh mục hợp lệ và trường bổ sung theo hợp đồng. Với hồ sơ 2.4, giữ bộ ánh xạ riêng. Tạo danh sách tài sản thiếu serial, bảo hành hoặc tài liệu vận hành theo mốc yêu cầu. Không tự điền dữ liệu hiện trường từ loại thiết bị.

Khi giao FM hoặc Digital Twin, lưu liên kết giữa ID tài sản do chủ đầu tư quản lý, mã thiết bị bên vận hành, IFC GUID và revision. Kèm thời điểm hiệu lực, nguồn và trạng thái xác minh. Thử nhập vào vùng thử nghiệm FM, xuất ngược để đối soát số lượng, khóa và đơn vị. Kiểm tra luồng cảm biến và quyền truy cập trong bước tích hợp riêng.

## F. Điều kiện phát hành worker

| Bộ dữ liệu tổng hợp cần tạo | Kết quả nghiệm thu tối thiểu |
|---|---|
| IFC2X3, IFC4, IFC4X3_ADD2 có biến thể thiếu thuộc tính, GUID trùng và placement chưa hỗ trợ | Phân biệt lỗi mô hình, lỗi tính năng và phần chưa kiểm. Ghi rồi đọc lại giữ các khóa bắt buộc |
| IDS đúng/sai XSD, tập rỗng, trường cấm, sai phiên bản, truy cập thực thể ngoài | Khớp kỳ vọng từng facet. Không truy cập mạng. Đối chiếu thêm [ca thử của buildingSMART](https://github.com/buildingSMART/IDS/tree/development/Documentation/ImplementersDocumentation/TestCases) tại commit đã khóa |
| Cặp khối kín xuyên nhau, chạm mặt, hở 49 mm và 51 mm, cặp vắt qua hai ô, bản sao đổi từ mm sang m | Với ngưỡng 50 mm, chỉ khe 49 mm vi phạm trong hai ca khe hở. Đổi đơn vị không đổi kết luận. Mỗi cặp được tính một lần |
| BCF có hai viewpoint, CDE giả lập mất phản hồi sau tạo topic và trả xung đột khi sửa | Đọc lại đủ GUID, liên kết và camera. Không tạo topic trùng, không ghi đè bản sửa đồng thời |
| CSV WBS, XLSX BOQ, COBie có khóa trùng hoặc tham chiếu gãy | Đối soát được ca 12 m³, chỉ đúng dòng sai, chặn phát hành khi còn lỗi bắt buộc |
| Tệp lớn, hủy giữa chừng, worker hết bộ nhớ, revision bị đổi sau duyệt | Không xuất báo cáo hoàn chỉnh giả, không phát hành revision khác, dọn vùng tạm và giữ điểm phục hồi hợp lệ |

So sánh đầu ra theo ý nghĩa sau khi chuẩn hóa thứ tự, UUID phát sinh và thời gian. Đo riêng thời gian, RAM cực đại, dung lượng tạm và tỷ lệ phần tử xử lý thành công. Ghi cấu hình CPU, phiên bản thư viện và bộ dữ liệu để tái lập phép đo.

**Phân phối mã nguồn mở.** Khóa phiên bản và checksum từng gói, kiểm tra tệp giấy phép trong bản phân phối và nguồn, lập SBOM và kèm thông báo cần thiết. [IfcOpenShell](https://docs.ifcopenshell.org/ifcopenshell.html) và [IfcTester](https://pypi.org/project/ifctester/) công bố LGPL-3.0-or-later. [Kết quả kiểm thư viện v0.17.0](dependencies.md) ghi nhận bcf-client 0.9.0 khai báo GPLv3, một số tệp nguồn ghi LGPL. Xác minh từng bản trước khi đóng gói và tạm loại thành phần có điều khoản chưa rõ khỏi bản phát hành mặc định. Tách quyền phân phối mã dự án khỏi quyền sử dụng dữ liệu mẫu, bảng phân loại, tiêu chuẩn và thư viện bên thứ ba.
