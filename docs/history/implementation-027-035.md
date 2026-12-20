# Các bước đã triển khai từ v0.27.0 đến v0.35.0

<a id="v0-27"></a>
#### 0.27.0 · Chặn kết quả thiếu căn cứ trước khi mở rộng

<!-- m27 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-27)** · Đã tái hiện [8 tình huống](../evidence.md) từ gói v0.26.0 rồi kiểm lại qua Hub. WK-B4 giữ 8 giờ công và chờ xác minh sản lượng. BO-11 còn thấy chênh −1 thanh. P7 giữ +3/−2/+1 mm, chưa đủ sổ đo. P01 trùng tên nhưng khác nội dung bị giữ riêng. W31 báo 100 m² trong kỳ, chưa tính lũy kế. WO-11 và WO-12 cùng chuyển ca, tỷ lệ tháng vẫn là 9/11.
<!-- /m27 -->

**Đã tái hiện trên dữ liệu giả định của v0.26.0** bằng [bộ ca gốc](../../examples/workbench/proof.py). Sao chép ca `base` của từng nghề, chỉ thay phần nêu trong bảng và chạy trong kho riêng. Đây là các phép thử bổ sung ngoài 216 ca đã đạt. Một số trường bổ sung chưa được bộ xử lý sử dụng. Kết quả khớp các trường đang hỗ trợ chưa xác nhận các trường đó.

| Mã và vị trí | Thay đổi đã thử → kết quả ở v0.26.0 | Yêu cầu để qua kiểm |
|---|---|---|
| E01 · R01 | Nguồn WK-B4 giữ 32 m². Chỉ sửa `work.reported` thành 132. [Bộ kiểm](../../servers/shift_common.py) vẫn tính 128 m² mới thay vì 28 | Chỉ ra cả hai giá trị, mã dòng và lần sửa. Không cộng 128, cũng không tự chọn 28 cho hồ sơ tranh chấp |
| E02 · R05 | Phiếu CV-18 giữ 18 chuyến. Đổi `output.quantity` thành 118, [nhật trình](../../servers/trade_equipment.py) trả 118 | Giữ dòng chuyến chờ, vẫn kiểm độc lập giờ làm, chờ và bảo trì |
| E03 · R09 | Nguồn BO-11 vẫn đếm 7 thanh. Đổi `bundles.counted` thành 8 thì [chênh lệch](../../servers/trade_transfer.py) từ −1 thành 0 | Không được làm mất chênh bằng cách sửa bảng làm việc. Cần phiếu đếm lại và căn cứ thay thế |
| E04 · R03 | T01 vòng 2 thuộc LOT-1. Thêm phiếu đo LOT-9 cùng vòng, cập nhật nguồn kèm theo. [Bộ kiểm](../../servers/shift_evidence.py) vẫn ghi `DA_DOI_CHIEU`, không loại phiếu lạc lô | Tách phiếu LOT-9, ghi lý do và kiểm lại tập bằng chứng bắt buộc của LOT-1. Chỉ giữ chờ kết luận phụ thuộc hoặc đang mâu thuẫn |
| E05 · R22 | P7 có thêm `station=T99` và `date=2080-03-04`. [Kết quả tọa độ](../../servers/site_design.py) vẫn là `pass` | Hiện riêng chênh tọa độ và việc chưa xác minh trạm, ngày. Thiếu sổ đợt đo thì chưa đủ căn cứ bàn giao |
| E06 · R31 | P01 có cùng tên và R2. Thêm hai giá trị `sha256` khác nhau dưới `received` và `checks` của `dl-evidence`. [Đối chiếu giao nộp](../../servers/delivery_readiness.py) vẫn báo `pass` | Phân biệt khớp danh mục với đã kiểm nội dung tệp. Chặn P01 khi dấu khác, không chặn P02. Đọc bản sao được phép trước khi xác nhận cùng tệp |
| E07 · R18 | Tuần trước làm 600/1.000 m². Chỉ nạp 100 m² phát sinh tuần sau thì [báo cáo](../../servers/pc_review.py) cho 100 lũy kế và 900 còn lại. [Hợp đồng đầu vào](../pc-inputs.md) hiện yêu cầu toàn lịch sử | Phát hiện chưa khai đủ lịch sử, cho xem 100 trong kỳ và để trống lũy kế. Khi có bản chốt hợp lệ, 0.29 phải nối được 700 đã làm và 300 còn lại |
| E08 · R33 | Chuyển WO-12 đang mở sang hạn 30/06, lập ngày 20/06. [Sổ tháng 7](../../servers/operations_fm.py) loại phiếu khỏi kỳ và chỉ chuyển WO-11 | Giữ tỷ lệ 9/11 trong tháng 7. Danh sách tồn cần chuyển phải có cả WO-11 và WO-12, tách hạn theo ngày và giờ máy |

**Việc mở đầu.** Dùng E01 làm ca kiểm đầu tiên cho [`Sources.link`](../../servers/shift_common.py). Kiểm mã dự án, tài liệu, lần sửa, bảng, mã dòng, giá trị và đơn vị đã chuẩn hóa. Trường hợp có chứng từ nhưng chưa tách được dòng thì báo rõ chỉ kiểm được tệp. Khi có sửa đổi hợp lệ, lưu bản cũ và lý do thay thế, không ghi đè nguồn. Dùng lại phần kiểm chung cho E02–E04, sau đó kiểm riêng trạm, tệp và kỳ. Mỗi ca phải có một bản khớp, một bản mâu thuẫn, một bản được sửa có căn cứ và một dòng độc lập.

<a id="v0-28"></a>
#### 0.28.0 · Nhận đúng việc và đúng bộ nguồn

<!-- m28 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-28)** · Ba bộ mẫu [CSV, JSON và Excel bốn trang](../workbench-manifest.md) cho cùng số khi nhập hai lần. Trong 16 dòng, T24 đổi từ 120 thành 145 m² gồm 5 m² sửa. Chỉ BB24 phải kiểm lại theo. Kết quả tuần là 620 m² mới và 540 m² nghiệm thu. [Ma trận ba yêu cầu](../standards-matrix.md) giữ cả hai căn cứ của Y03 cho đến khi người kiểm xác nhận lựa chọn và ngoại lệ.
<!-- /m28 -->

1. **Chọn lệnh.** Cập nhật [định tuyến](../../servers/work_router.py), [câu theo nghề](../../servers/professional.py) và [hướng dẫn](../../servers/coach.py) bằng 72 câu trong phụ lục. Đầu tiên xử lý 14 câu chưa đến đúng lệnh của việc đã có. Khi câu thật sự thiếu dữ liệu, hỏi đúng nguồn hoặc chọn giữa hai sản phẩm. Không hiển thị lệnh tương lai như công cụ đang dùng được.
2. **Nhập tệp.** Mở rộng [`servers.workbench_input`](../../servers/workbench_input.py) từ một bảng sang nhóm bảng có bản kê. Giữ mã chữ, đơn vị gốc, lần sửa, trang tính, ô, dấu nguồn và cách đổi. Bản kê có bảng bắt buộc, phạm vi và ngày chốt. Thử một sổ Excel nhiều trang, một bộ CSV tách tệp và JSON tương đương. Ba đường nhập phải cho cùng kết quả. Không thực thi macro hay suy giá trị ô công thức thiếu căn cứ.
3. **Tra tiêu chuẩn.** Mở rộng [`standards-trace`](../../skills/standards-trace/SKILL.md) và [`standard_clause_trace`](../../servers/standards_review.py) để lập ma trận nhiều căn cứ theo từng yêu cầu. Lưu số hiệu, phiên bản, phạm vi, địa bàn, ngày, điều khoản, người xác nhận và quyền đọc. Trong 3 yêu cầu có 1 xung đột, vẫn truy được 2 yêu cầu độc lập. Giữ cả hai căn cứ của yêu cầu còn lại chờ xác minh. Không sao chép toàn văn hoặc tự chọn văn bản có hiệu lực.
4. **Đọc lại kết quả.** Phân biệt rõ bài mẫu và hồ sơ công việc, hiển thị dòng gốc, giá trị sau quy đổi, lý do chờ, người nhận và bản thay thế. Khi có nguồn đổi, chỉ đánh dấu lại các dòng phụ thuộc. Xuất CSV, JSON, Excel khi có thư viện và bản tóm tắt có thể kiểm lại. Tiếp tục đúng vai trò bằng `project_resume`, chỉ lưu khi được giao.

<a id="v0-29"></a>
#### 0.29.0 · Chốt tuần và giải trình với PM

<!-- m29 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-29)** · Đã ghép [R17–R20](../assignments.md). Bốn đầu việc có thêm 16 ca, tổng cộng 232 ca theo nghề. [Chuỗi tiến độ](../period-chain.md) chạy 16 lệnh cho mỗi bản. W30 làm 600, W31 thêm 100 m². Sửa T24 giảm 5 m² thì lũy kế còn 695, nghiệm thu 630, còn thi công 305 và cần 244 giờ công. Chi phí dự báo tách khỏi chuyển nhóm và chứng từ chi.
<!-- /m29 -->

[R17](../roles-management-plan.md#audit-17) xác nhận phân bổ theo mũi. [R18](../roles-management-plan.md#audit-18) đối chiếu hai lần chốt, [R19](../roles-management-plan.md#audit-19) nối việc sau họp, [R20](../roles-management-plan.md#audit-20) giải thích biến động dự báo. Bổ sung `project-period-review` và `project_controls_reconcile_periods` giữa bước đọc dữ liệu kỳ và lập báo cáo.

- Chạy hai tuần theo [chuỗi lệnh MS Project và Excel](../project-controls-plan.md#period-audit). Thử đổi TaskUID, đổi đường cơ sở, chứng từ sửa hồi tố, ngày nghỉ và thiếu giờ công. So lịch với lượng còn lại trước khi đề xuất bù tiến độ.
- Bàn giao bảng chênh hai kỳ, biểu đồ kế hoạch – thực hiện – nghiệm thu, nhu cầu nhân lực từng ngày, chi phí và danh sách việc cần quyết định. Kiểm một phương án không thể bố trí và một phương án giảm đỉnh nhân lực nhưng lùi ngày hoàn thành.

<a id="v0-30"></a>
#### 0.30.0 · Từ thay đổi thiết kế đến bản in Shopdrawing

<!-- m30 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-30)** · Đã nối [R27–R30 và R36](../design-chain.md) qua bản trích, kết quả kiểm và PDF. Tải EQ-01 đổi 10 → 13,2 kN, hai cửa gió lệch −6 và +6 L/s. Tìm đúng hai tờ cần xem lại và tám tờ giữ nguyên. BCF-08 tách nhánh vẫn chờ. Chín vị trí đã thêm 36 ca, tổng 252 ca theo nghề.
<!-- /m30 -->

- **Kết cấu và CSI** · [R27](../roles-design-plan.md#audit-27) theo [quy trình CSI](../roles-specialist-plan.md#csi) từ `csi_tables_import` qua `csi_model_audit`, `csi_results_compare` đến `structural_revision_reconcile`. Ưu tiên bảng ETABS đối chiếu phản lực sang SAFE. Lập bộ kiểm riêng cho SAP2000 và CSiBridge. Mỗi sản phẩm cần bản xuất có phiên bản phần mềm, lần chạy, trạng thái tính, trục, trường hợp tải và đơn vị được xác nhận. Không dùng kết quả cũ khi bảng gán tải đã đổi. Tách kiểm bản trích khỏi kết nối API và tính toán thiết kế.
- **Cơ điện và phối hợp** · [R28](../roles-design-plan.md#audit-28) nối thiết kế với phiếu đo qua `mep_airflow_reconcile`. [R29](../roles-design-plan.md#audit-29) truy đối tượng đổi tới tờ và khung nhìn. [R30](../roles-design-plan.md#audit-30) kiểm GUID bị đổi hoặc tách trước khi chuyển chủ đề BCF cũ sang lần kiểm mới.
- **Shopdrawing** · [R36](../roles-specialist-plan.md#audit-36) nhận tờ ưu tiên, nền đúng phiên bản, kích thước đối chứng, phiếu vật tư và RFI. Đối chiếu bản trích bằng `cad_shopdrawing` hoặc `revit_model_package` khi phù hợp, rà từng đoạn bằng `shopdrawing_package_review`, kiểm danh mục bằng `docs_propose_batch` và bổ sung `shopdrawing_print_check` cho bản PDF thử. Đầu ra gồm tờ nháp, bảng thay đổi, vị trí đo và danh mục tờ còn vướng. Không tự lập bản vẽ đã ký hoặc xuất bản từ ứng dụng.

Nghiệm thu bằng một thiết bị đổi quy cách. Chỉ đúng dòng tải, đầu nối, tờ, khung và vấn đề phối hợp bị ảnh hưởng. Giữ nguyên thiết bị ở tầng khác. Nếu thiếu liên kết giữa hai bộ môn, phải nêu mã cần bổ sung.

<a id="v0-31"></a>
#### 0.31.0 · Giao ca tại hiện trường

<!-- m31 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-31)** · Đã ghép [R01–R10 với R17](../shift-chain.md). Có 19 vị trí được bổ sung 76 ca, tổng 292 ca theo nghề. Nhật ký 33 m² mới và 4 m² sửa lại. BB-12-B đưa số có biên bản lên 30 m², nghiệm thu lên 29 m². R17 giữ riêng 4 m² chờ nghiệm thu. Thử ca chồng giờ, ca qua đêm và phiếu đúng 04 giờ.
<!-- /m31 -->

- [R01–R05](../roles-field-plan.md#audit-01) đối chiếu người, mũi, lần sửa, mẫu thí nghiệm, điểm danh đầu ca và phiếu máy. Bổ sung `qa_test_trace` và `hse_roster_reconcile`. Không dùng xác nhận đóng việc của một tổ để kết luận cho khu vực khác.
- [R06–R10](../roles-field-plan.md#audit-06) ghép nhãn kiện, đoạn xây và mặt trát, sê-ri, thẻ bó và lô vật liệu hàn. Dùng mã người đã ẩn danh và bằng chứng được phép lưu. Không đánh đồng đã lắp, đã kiểm và đã nghiệm thu.
- Thử hai ca giao nhau, ca qua nửa đêm, biên bản đến muộn và phiếu thay thế. Giao cho chỉ huy trưởng một bảng sản lượng mới, việc sửa lại, số chờ, giờ công, ca máy và các chứng từ chưa khớp. Không biến kết quả kiểm hồ sơ thành chỉ dẫn vận hành.

<a id="v0-32"></a>
#### 0.32.0 · Từ hồ sơ mời thầu tới thanh quyết toán

<!-- m32 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-32)** · Đã ghép [R11–R16 với hiện trường, tiến độ và PM](../supply-chain.md). 25 vị trí có thêm 100 ca, tổng 316 ca theo nghề. Phụ lục 240 → 265 → 270 m. Đợt giao dời 18 → 21/07, B5 thiếu 40 → 70 m. Sau khi trả hàng, số đã chi giữ 20 triệu đồng. Sửa BB-14 làm đề nghị giảm 415 → 413 triệu, số đã nhận giữ 200 triệu.
<!-- /m32 -->

- [R12](../roles-management-plan.md#audit-12) nối chuỗi phụ lục vào BOQ. [R13](../roles-management-plan.md#audit-13) phân nguồn hàng theo ngày cần, [R11](../roles-management-plan.md#audit-11) so phiếu giao với nhập thực tế. [R16](../roles-management-plan.md#audit-16) dùng `material_invoice_reconcile` để giải trình hóa đơn gộp, kể cả một lần giao bị trả lại.
- [R14](../roles-management-plan.md#audit-14) theo dõi thay đổi mã cấu kiện, [R15](../roles-management-plan.md#audit-15) dùng `contract_event_trace` để ghép sự kiện và phản hồi đúng thời điểm. Kết nối sang R20 qua đối chiếu được người nhận kiểm lại.
- Đổi ngày giao một đợt và sửa một biên bản. Số thiếu theo ngày và giá trị đề nghị phải đổi đúng phần liên quan. Giữ nguyên số đã chi khi không đổi chứng từ chi. Kiểm riêng giao thiếu, hóa đơn trùng và sự kiện không có ngày nhận.

<a id="v0-33"></a>
#### 0.33.0 · Khảo sát, thiết kế và hoàn công

<!-- m33 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-33)** · Đã nối [R21–R26 và tờ triển khai](../survey-chain.md). Tổng 340 ca theo nghề gồm 124 ca mới cho 31 vị trí. BM1 đổi 10 mm tại E2 làm L1 khép +2 → +12 mm, P7 đổi ΔZ +1 → +11 mm và ảnh hưởng hai bản tính móng. Rà lại A-01 với hai RFI và một đoạn lệch, giữ A-02.
<!-- /m33 -->

[R21](../roles-design-plan.md#audit-21) và [R22](../roles-field-plan.md#audit-22) dùng chung kiểm trạm, đợt đo và hệ quy chiếu, nhưng có hai đầu ra là nền thiết kế và chênh hoàn công. [R23](../roles-design-plan.md#audit-23) bổ sung `geo_water_level_review`. [R24](../roles-design-plan.md#audit-24) bổ sung `design_door_reconcile`. [R25](../roles-design-plan.md#audit-25) kiểm đồ đóng theo ô thực đo, [R26](../roles-design-plan.md#audit-26) rà tuyến ngầm theo số liệu có xác nhận.

Thử đổi cao độ một mốc, đổi mã phòng và thay trích đo. Chỉ rõ điểm, hố, phòng và tờ phải kiểm lại. Không tính chung số đo khác hệ, không tự biến kích thước trên ảnh thành kích thước thi công. Bàn giao bảng trước và sau, sơ đồ phạm vi, trạm hoặc tờ nguồn và câu hỏi gửi đúng chủ trì.

<a id="v0-34"></a>
#### 0.34.0 · Yêu cầu BIM, bàn giao, pháp lý và vận hành

<!-- m34 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-34)** · Đã ghép [R31–R35](../delivery-chain.md) và đủ 36 vị trí với 144 ca mới. Kiểm riêng phạm vi 7 trong 12 tường. Mức đầy đủ dữ liệu thiết bị 47/50 → 48/50. Phiên bản P01 V03 làm đổi phòng EQ-01, chỉ mở lại P04, P05. Biên nhận giấy phép tách khỏi BIM và theo từng lần gửi. Tháng 7 giữ 9/11 dù chuyển thêm WO-12 từ tháng 6.
<!-- /m34 -->

- [R35](../roles-specialist-plan.md#audit-35) xác định phạm vi tài sản phải có. [R34](../roles-specialist-plan.md#audit-34) xác định đối tượng nào thuộc quy tắc. [R31](../roles-design-plan.md#audit-31) nối tệp đã kiểm với gói giao và thay đổi sau bàn giao. [R33](../roles-management-plan.md#audit-33) nhận đúng tài sản và phiếu còn mở. Không dùng chính tệp đang thiếu làm danh mục đối chứng.
- [R32](../roles-management-plan.md#audit-32) kiểm vòng bổ sung giấy phép theo mã yêu cầu. Cùng một lần sửa bản vẽ có thể liên quan cả gói BIM lẫn hồ sơ giấy phép. Theo dõi hai biên nhận độc lập.
- Thử tệp bị thay nội dung dù trùng tên, một tài sản đổi vị trí và phiếu quá hạn từ kỳ trước. Kiểm lại số lượng đủ căn cứ, danh mục cần trả, biên nhận còn thiếu và phiếu phải chuyển ca.

<a id="v0-35"></a>
#### 0.35.0 · Nghiệm thu trước khi đề xuất áp dụng

<!-- m35 -->
**[Đã kiểm ngoại tuyến](../../COORDINATION.md#check-35)** · Hoàn thành các mốc v0.27.0–v0.35.0 trong phạm vi ngoại tuyến. [Đối chứng](../acceptance-35.md) gồm 216 ca gốc và 144 ca bổ sung, 108 câu giao việc, 324 tình huống dừng, sáu tuyến gốc và sáu tuyến biến đổi. Người nhận kiểm lại 23 chỉ tiêu thay đổi và 30 chỉ tiêu giữ nguyên. [Sổ sáu trang](../../examples/workbench/assurance-results.xlsx) để trống bằng chứng thực tế của cả 36 vị trí.
<!-- /m35 -->

1. **Theo từng nghề.** Giữ 216 ca của bộ gốc. Thêm tối thiểu 4 ca cho mỗi đầu việc mới, tổng 144 ca bổ sung. Mỗi nhóm gồm một kết quả đối chứng, một lỗi chỉ ở một phần hồ sơ, một lần sửa hoặc nhập lặp và một lần trả lại rồi tiếp tục đúng dự án. Mục tiêu tối thiểu 360 ca theo nghề. Chưa tính các thử nghiệm định tuyến, lỗi chung và liên thông vào con số này.
2. **Theo cách giao việc.** Chạy lại 36 câu gốc và 72 câu mới có trong phụ lục. Với các câu đã có đủ thông tin, chọn đúng tác vụ. Câu thiếu nguồn hoặc quyền phải nêu phần thiếu, không chuyển sang thao tác trực tiếp. Có bộ kiểm riêng cho xung đột vai trò, phủ định và phép kiểm không được phép chạy.
3. **Liên thông.** Chạy lại [6 tuyến hiện tại](../professional-acceptance.md) rồi thử thêm 6 lượt biến đổi có chủ đích, lần lượt là thay phân bổ biên bản, lùi một đợt hàng, đổi mốc đo, sửa chấm công sau chốt, đổi tệp IFC cùng tên và nhận phản hồi của vòng giấy phép cũ. Người nhận đối chiếu độc lập từng thay đổi. Phải chứng minh cả các giá trị không đổi.
4. **Ở cuối từng mốc.** Chỉ công nhận chức năng mới khi skill, lược đồ, quyền, xử lý, định tuyến, mẫu, ca chặn, CLI, MCP, trang Việt/Anh và danh sách đóng gói cùng khớp. Mở lại CSV, JSON và Excel. Kiểm thiếu thư viện, nguồn sai đơn vị, dữ liệu lặp, màn hình nhỏ và lớn. So gói dựng mới với SHA-256 và chạy từ bản giải nén sạch. Cập nhật HANDOFF, COORDINATION và kết quả trong ROADMAP.
5. **Tại đơn vị.** Với từng nghề, cần một bộ hồ sơ được phép dùng có hai lần sửa, một tình huống thiếu hoặc sai, kết quả đối chứng độc lập và phản hồi của người nhận. Lưu mã bằng chứng, phiên bản ứng dụng, sai khác, người kiểm và trạng thái riêng ngoài dữ liệu công khai. Thiếu nguồn hoặc môi trường thì ghi chờ kiểm trực tiếp và tiếp tục các phần độc lập. Việc phát hành 1.0 còn phụ thuộc các điều kiện kiểm tại đơn vị.
