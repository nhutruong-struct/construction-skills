# Kỹ sư quản lý dự án · Theo dõi khối lượng, nhân lực và tiến độ

[Lộ trình 0.29](history/implementation-027-035.md#v0-29) · [Đối chiếu hai kỳ](#period-audit) · [Kế hoạch ban đầu](history/roadmap-through-026.md#m18) · [Kỹ sư tiến độ](roles-management-plan.md#r18) · [Kỹ sư thi công](roles-field-plan.md#r02) · [QS](roles-management-plan.md#r14) · [Giám đốc dự án](roles-management-plan.md#r20)

**Tình huống nhận việc.** “Sáng thứ Hai tôi họp giao ban. Tính đến cuối thứ Sáu, từng mũi chậm ở đâu, còn bao nhiêu khối lượng, tổ nào thiếu người và nếu điều chuyển tổ thì mốc bàn giao thay đổi thế nào?”

**Sản phẩm mong đợi.** Một trang báo cáo tuần có thể lần về từng dòng Excel, biểu đồ tiến độ và nhân lực, danh sách việc cần tháo gỡ và bảng so sánh phương án. Kỹ sư quản lý dự án lập và giải trình. Chỉ huy trưởng xác nhận mặt bằng, nguồn lực. Kỹ sư tiến độ kiểm logic. QS xác nhận cơ sở khối lượng. PM xem xét quyết định.

## 1. Chọn cách bắt đầu theo hồ sơ đang có

Skill nghiệp vụ `project-controls` nhận cả lời giao việc tiếng Việt và tiếng Anh. Nếu người dùng nói “tôi là kỹ sư QLDA” thì hỏi sản phẩm cần giao trước khi chọn vai trò gần nhất. Không bắt người dùng chọn mã nghề. Câu hỏi đầu tiên cho bài theo dõi là “Ngày chốt và bản tiến độ cơ sở nào đã được xác nhận để so sánh?”

| Nguồn hiện có | Việc làm được ngay khi triển khai | Phần còn chờ |
|---|---|---|
| MS Project Desktop và sổ hiện trường | Khóa bản cơ sở, lấy bản cập nhật, danh sách công việc, quan hệ, lịch, nguồn lực, phân công và nhật ký theo ngày | Thiếu phân công theo thời gian thì chưa xác định được giờ quá tải từng ca |
| Chỉ có Excel | Dùng mẫu bảng ở mục 2, kiểm khóa, lập biểu đồ theo kỳ và dự báo từ khối lượng còn lại. Tính đường găng khi đủ logic và lịch | Thiếu liên kết trước sau thì chỉ báo mốc lệch so với kế hoạch, chưa gọi là đường găng |
| Chỉ có tệp MPP hoặc bản in PDF | Xin bản xuất XLSX, CSV hoặc XML của lần sửa tương ứng. Có thể lập danh sách mốc từ trích đoạn đã kiểm thủ công | Chưa đọc trực tiếp MPP. Không suy lịch, công việc ẩn hay quan hệ từ độ dài thanh Gantt |
| Chưa có tiến độ gốc | Ghi nhận thực tế, vướng mắc, công việc còn lại và danh mục nguồn cần xin. Trình bản dự kiến đầu tiên để người phụ trách xác nhận | Không lấy bản cập nhật mới nhất thay bản gốc, không báo chậm so với mốc chưa xác định |

### Thao tác trong MS Project Desktop

Các lệnh dưới đây dành cho người lập tiến độ trên **bản sao được phép dùng**. Tên menu căn cứ tài liệu Microsoft, cần kiểm lại với phiên bản và ngôn ngữ cài tại đơn vị. Hub chưa điều khiển MS Project.

1. Đối chiếu mã dự án, lịch, múi giờ, ngày bắt đầu, mốc hợp đồng, số hiệu bản gốc và bản cập nhật. Xác định Baseline nào được duyệt và lưu dấu vết. Chỉ khi được giao tạo bản cơ sở trên bản thử mới dùng [Project → Set Baseline → Set Baseline](https://support.microsoft.com/en-us/project/set-and-save-a-baseline). Không ghi đè đường cơ sở để làm mất sai lệch.
2. Chọn [Project → Status Date](https://support.microsoft.com/en-us/project/set-the-status-date-for-project-reporting) theo thời điểm chốt. Xem [View → Gantt Chart → Tracking Gantt](https://support.microsoft.com/en-us/project/review-the-progress-of-your-schedule). So Baseline Start/Finish với Start/Finish, Actual Start/Finish, Remaining Duration, Actual Work, Remaining Work và Total Slack. Phân biệt thời lượng công việc với giờ công.
3. Mở [Resource Usage](https://support.microsoft.com/en-us/project/view-resource-workloads-and-availability-in-project-desktop) và Task Usage để kiểm phân công theo ngày, lịch nghỉ, đơn vị nguồn lực và khoảng trùng. Đối chiếu bảng chấm công và nhân lực thực tế theo tổ. Không dùng số người duy nhất trong cả tuần làm số người có mặt cùng lúc.
4. Dùng [File → Export → Save Project as File → Microsoft Excel Workbook](https://support.microsoft.com/en-us/project/export-your-project-to-excel). Lưu bảng ánh xạ cột, xuất công việc, nguồn lực và phân công cùng phiên bản. Kiểm số dòng trước/sau, kể cả dữ liệu bị lọc. Nếu bản Excel thiếu lịch hoặc quan hệ chi tiết, yêu cầu thêm bản xuất [Project XML](https://learn.microsoft.com/en-us/office-project/xml-data-interchange/project-element?view=project-client-2016). Không giả định bản xuất có đủ phân bổ theo ngày.
5. Trên bản sao thử riêng, có thể so kết quả thủ công với [Resource → Level All](https://support.microsoft.com/en-us/project/distribute-project-work-evenly-level-resource-assignments). Lưu điều kiện trước khi cân bằng và các công việc bị dời hoặc chia nhỏ. Kết quả cân bằng là một phương án so sánh, chưa chứng minh đã đạt thời hạn hoặc chi phí tốt nhất.

### Thao tác trong Excel

Tách bảng nguồn, bảng quy đổi và báo cáo. Mỗi bảng có một dòng tiêu đề, mỗi dòng mang một khóa rõ ràng. Giữ mã có số 0 đầu dưới dạng văn bản. Dùng [Data → From Table/Range trong Power Query](https://support.microsoft.com/en-gb/excel/get-started/import-from-an-excel-table) để chuẩn hóa dữ liệu đã chọn, giữ cột gốc và bảng dòng lỗi. Chỉ làm mới nguồn cục bộ được phép. Đối chiếu tổng kiểm soát sau khi cập nhật [PivotTable](https://support.microsoft.com/en-gb/excel/refresh-pivottable-data?nochrome=true).

## 2. Mẫu nhập dự kiến cho một lần chốt

Tệp `Controls-input.xlsx` hoặc các CSV tương ứng, kèm bảng kê mã dự án, phiên bản nguồn, ngày chốt, múi giờ, phiên bản lịch, số dòng và người cung cấp. Đây là thiết kế đầu vào mới, chưa phải định dạng mà `schedule_import` đọc trực tiếp.

| Trang tính | Cột tối thiểu và quy tắc |
|---|---|
| `Tasks` | Project, TaskUID, WBS, Name, Area, CalendarUID, Summary, Milestone, BaselineID, BLStart, BLFinish, Start, Finish, ActualStart, ActualFinish, RemainingMin, Constraint. Khóa là dự án + UID trong cùng dòng phiên bản. Khi xuất từ tệp khác phải đối chiếu bảng mã. Không nối bằng số thứ tự dòng |
| `Links`, `Calendars` | PredecessorUID, SuccessorUID, Type, Lag, LagUnit. Một dòng mỗi quan hệ. Mã lịch, ngày làm, khoảng giờ, ngày nghỉ, ngoại lệ, múi giờ. Không tự đổi quan hệ khác FS thành FS |
| `Quantities`, `PlanByDay` | BOQ, vị trí, TaskUID, đơn vị, khối lượng được duyệt, ngày, khối lượng kế hoạch trong ngày và tỷ lệ phân bổ. Tổng phân bổ một dòng nguồn phải khớp 100%. Không tính lại dòng tổng hợp |
| `Progress` | Ngày/ca, tổ, TaskUID, BOQ, vị trí, mã phiếu, lần sửa, khối lượng mới, làm lại, nghiệm thu, mã biên bản. Ghi rõ số trong kỳ hay lũy kế. Các phiếu chia cho nhiều việc cần bảng phân bổ riêng |
| `Resources`, `Assignments` | ResourceUID, nghề, tổ, lịch, sức chứa theo ca. AssignmentUID, TaskUID, ResourceUID, ngày/ca, giờ bắt đầu và kết thúc, số người, giờ công kế hoạch, thực tế và còn lại. Phân biệt một cá nhân với một đội. Thiếu giờ chi tiết thì chỉ kiểm theo ngày |
| `Constraints`, `Decisions` | Mã vướng mắc, công việc, mặt bằng, vật tư, điều kiện nghiệm thu, ngày sớm nhất, người xử lý, hạn, trạng thái, nguồn. Ghi riêng mốc bắt buộc, giới hạn nhân lực, đơn giá được phép và phương án được quyết định |

**Kiểm đầu vào.** Từ chối ghép nếu khác dự án, thiếu UID hoặc trùng khóa chưa xử lý. Tách dòng tổng, quan hệ vòng, công việc thủ công, quan hệ liên dự án, ca chồng, ngày thực tế sau ngày chốt, đơn vị không khớp và phiên bản bị thay. Giữ phần đủ căn cứ để báo cáo. Liệt kê rõ phần không thể tính lại bằng Hub.

### Kiểm chéo báo cáo bằng Excel

Trên bản sao thử, tạo bảng `Log` chỉ gồm sản lượng mới từng ngày đã đối chiếu. Mỗi dòng có `RowID` duy nhất sau khi xử lý phiên bản, `WorkKey` ghép dự án + TaskUID + mã BOQ + vị trí + đơn vị, `Day` là ngày làm việc và `NewQty` là số thực hiện mới. Tách phần làm lại, số lũy kế và các dòng chưa rõ số lượng sang bảng khác. Với nguồn phân bổ, mỗi dòng con có ID riêng và lưu ID cha để kiểm tổng.

| Kiểm gì | Công thức mẫu | Cách đọc |
|---|---|---|
| Một dòng có bị nhập trùng | `=COUNTIFS(Log[RowID],[@RowID])` trong bảng Log | Khóa trống hoặc kết quả khác 1 thì đưa ra rà soát trước khi tổng hợp |
| Có nhật ký trong kỳ | `=COUNTIFS(Log[WorkKey],$A5,Log[Day],">="&$B$1,Log[Day],"<"&($C$1+1))` tại B5 | A5 là mã việc đã ghép, B1 và C1 là ngày đầu và cuối kỳ. So tiếp với danh sách ca phải báo để phát hiện ca thiếu |
| Sản lượng mới trong kỳ | `=IF(B5=0,"",SUMIFS(Log[NewQty],Log[WorkKey],$A5,Log[Day],">="&$B$1,Log[Day],"<"&($C$1+1)))` tại C5 | Không có phiếu thì để trống. Có phiếu hợp lệ ghi 0 thì giữ 0. Nếu còn ca thiếu, ghi rõ đây là tổng tạm tính |
| Tỷ lệ hoàn thành theo khối lượng | `=IF(OR(NOT(ISNUMBER(D5)),NOT(ISNUMBER(E5)),E5<=0),"",D5/E5)` | D5 là lũy kế đã đối chiếu đến ngày chốt, E5 là khối lượng được duyệt cùng phạm vi. Định dạng phần trăm và đánh dấu khi vượt 100% |

Dùng [COUNTIFS](https://support.microsoft.com/en-us/excel/functions/countifs-function) và [SUMIFS](https://support.microsoft.com/en-us/excel/functions/sumifs-function) với dấu phân tách theo cấu hình máy. Thử bằng hai phiếu 32 m² gồm 4 m² sửa lại và 12 m² mới. Sau khi tách phần sửa, báo cáo phải tính 28 + 12 = 40 m². Nhập trùng phiếu thứ hai phải báo trùng. Không cộng biên bản nghiệm thu vào sản lượng mới.

## 3. Lệnh và mức hỗ trợ

### Có thể chạy trên mẫu hiện tại

PowerShell 7.3 trở lên tại thư mục gốc, chế độ truyền đối số mặc định. Các lệnh dưới đây tạo kho thử SQLite cục bộ. Chỉ dùng tệp tổng hợp trong repo. `add` đăng ký bản sao vào kho. Giá trị mới cần mã tệp mới.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B -m examples.workbench.prepare
$hub = @('--root','.qa/roles-demo','--project','demo-roles','--mode','read_only')
& $py -B -m servers.local @hub add acts templates/schedule.csv
& $py -B -m servers.local @hub add cols examples/tables/columns.json
& $py -B -m servers.local @hub add cal examples/tables/calendar.json
$import = & $py -B -m servers.local @hub call schedule_import '{"source_id":"acts","format":"csv","mapping_id":"cols"}' | ConvertFrom-Json
$cpm = @{schedule_id=$import.schedule_id; calendar_id='cal'; data_date='2026-07-27'} | ConvertTo-Json -Compress
& $py -B -m servers.local @hub call schedule_cpm $cpm
```

Mẫu [lịch công việc](../templates/schedule.csv) dùng một lịch làm việc, quan hệ FS, thời lượng và độ trễ theo phút. Kết quả đã đối chiếu có 3 công việc găng, kết thúc lúc 16 giờ ngày 30/07/2026 theo UTC+07. Xem thêm [bài tổng hợp tiến độ và chi phí](tables.md), [liên kết hai lần chốt](link-4d5d.md) và [kế hoạch ngắn hạn](../skills/planning-lookahead/SKILL.md).

<a id="cần-phát-triển"></a>
### Chạy chuỗi lệnh trên nguồn mẫu

**Cách dùng bản ngoại tuyến.** Chạy `examples.workbench.prepare` **một lần** cho cả năm phụ lục. Dùng lại thư mục thử cho các lệnh bên dưới. Đọc các tệp `requests` và `manifest.json` để biết mã nguồn cụ thể. Với hồ sơ thay đổi, tạo mã nguồn riêng, chạy lại các bước liên quan và đổi mã đầu vào theo kết quả mới. Không gán nguồn mẫu cho hồ sơ thực.

Mỗi lệnh kiểm theo nghề cấp mã báo cáo và mã tệp kết quả. [Xem cách xuất JSON, CSV và Excel](workbench.md). Tên tệp, biểu mẫu của đơn vị và tình huống mở rộng trong từng mục là gợi ý bàn giao. [Bộ nghiệm thu](professional-acceptance.md) ghi đúng dữ liệu và những phép kiểm đã chạy.

[Xem dữ liệu, cách nhập và đầu ra](pc-inputs.md) · [Mô phỏng rủi ro và so phương án](schedule-options.md). Tệp MPP gốc và bảng xuất khác cấu trúc cần được chuẩn hóa trước. Bộ đọc không tự mở MS Project hoặc Excel trên máy.

| Thứ tự | Tên yêu cầu và công cụ | Đầu vào → kết quả dự kiến |
|---|---|---|
| 1 | `pc-import.json` → `project_schedule_import` | Bảng kê nguồn, cấu hình cột, bản cơ sở, bản cập nhật → mô hình dữ liệu đã chuẩn hóa, danh sách trường không đọc được, số dòng đối chiếu. Ưu tiên XLSX/CSV, sau đó XML qua bộ đọc riêng. Không nạp XML trực tiếp vào kho hiện tại |
| 2 | `pc-progress.json` → `progress_quantity_track` | Công việc + BOQ + kế hoạch ngày + nhật ký + biên bản → khối lượng trong kỳ, lũy kế, hoàn thành thực tế, đã nghiệm thu, còn lại và danh sách sai lệch |
| 3 | `pc-labor.json` → `labor_capacity_review` | Lịch, tổ, phân công, bảng chấm công → người theo ca, giờ công, năng suất, thiếu/thừa, thời điểm và công việc gây quá tải |
| 4 | `pc-forecast.json` → `schedule_update_review` | Ngày chốt, khối lượng còn lại, năng suất có nguồn, thời lượng còn lại và vướng mắc → dự báo theo lịch, trễ sớm, đường găng và kế hoạch 2–6 tuần. Dùng lại `schedule_cpm`, `planning_lookahead` khi đủ điều kiện |
| 5 | `pc-risk.json`, `pc-options.json` → `schedule_risk`, `schedule_optimize` | Chỉ chạy đánh giá rủi ro nếu có giả định và mô hình được giao. So lịch, chi phí và đỉnh nhân lực cho từng phương án có thể thực hiện |
| 6 | `pc-report.json` → `project_controls_report` | Các ID kết quả cùng ngày chốt → bảng tính báo cáo, danh mục việc mở, dự thảo cập nhật theo TaskUID và tệp JSON truy vết. Dẫn số tiền từ `bim_link_4d5d` và `project_forecast_review` khi đủ dữ liệu |

```powershell
# Các yêu cầu mẫu chạy độc lập. Với bộ dữ liệu mới, cập nhật các ID ở bước kế tiếp.
& $py -B -m servers.local @hub call project_schedule_import '@.qa/roles-demo/requests/pc-import.json'
& $py -B -m servers.local @hub call progress_quantity_track '@.qa/roles-demo/requests/pc-progress.json'
& $py -B -m servers.local @hub call labor_capacity_review '@.qa/roles-demo/requests/pc-labor.json'
& $py -B -m servers.local @hub call schedule_update_review '@.qa/roles-demo/requests/pc-forecast.json'
& $py -B -m servers.local @hub call schedule_risk '@.qa/roles-demo/requests/pc-risk.json'
& $py -B -m servers.local @hub call schedule_optimize '@.qa/roles-demo/requests/pc-options.json'
& $py -B -m servers.local @hub call project_controls_report '@.qa/roles-demo/requests/pc-report.json'
```

Đối số trong mẫu `pc-progress.json` trên kho giả định. Bảng khối lượng giữ cả số liệu và quy tắc tính, không dựa vào màu ô Excel.

```json
{"schedule_id":"pc-schedule","plan_by_day_id":"pc-plan","boq_links_id":"pc-boq","daily_id":"pc-diary","accepted_id":"pc-qa"}
```

Hai tệp mẫu sau khớp [đặc tả hiện có](../schemas/tools.json), đã chạy trên hai bộ lịch riêng từ 0.22. Mẫu `net-w30` là mạng công việc dùng cho rủi ro, `pkg-w30` là các công việc có phương án bố trí nguồn lực. Chỉ chạy nhánh rủi ro khi đã có mô hình phân bố và tương quan. Với cùng hạt giống và đầu vào, kiểm lại mốc P50, P80 và số lần trễ. Khi so phương án, báo cả trường hợp không có lịch thỏa các điều kiện.

`pc-risk.json`

```json
{"schedule_id":"net-w30","risk_model_id":"risk-w30","milestone_id":"handover-b","trials":1000,"seed":42}
```

`pc-options.json`

```json
{"schedule_id":"pkg-w30","constraints_id":"crew-w30","objective":"finish"}
```

<a id="options"></a>
## 4. Kiểm thử bằng một tuần điển hình

**Câu hỏi điều hành.** “Đội cần hoàn tất 1.000 m². Đến ngày chốt kế hoạch là 650 m², đã làm mới 600 m², được nghiệm thu 540 m². Còn bốn ca làm việc đến hạn. Phương án nào theo kịp và ảnh hưởng đến mũi khác thế nào?”

- Báo khối lượng kế hoạch 65%, đã làm 60%, đã nghiệm thu 54%. Chậm 50 m² so kế hoạch, 60 m² đã làm chờ nghiệm thu và 400 m² chưa thi công. Phần trăm thời lượng trong Project và phần trăm khối lượng là hai chỉ số riêng.
- Trên mẫu, 600 m² mới dùng 480 giờ công cùng phạm vi. Năng suất quan sát là 1,25 m²/giờ công. Nếu tiếp tục với năng suất này, phần còn lại cần 320 giờ công. Ca mẫu dài 8 giờ. Chỉ so sánh theo giả định cùng năng suất, đủ mặt bằng và vật tư. Không suy năng suất khi mẫu thiếu giờ công hoặc lẫn phần sửa lại.
- Khi dự án có nhiều đơn vị, lập đường cong lũy kế riêng theo đơn vị hoặc dùng trọng số được duyệt theo giá trị hay giờ công. Không cộng trực tiếp m², m³ và tấn. Thiếu trọng số thì chưa báo một tỷ lệ chung.

| Phương án giả định | Năng lực và dự báo | Kiểm trước khi trình |
|---|---|---|
| Giữ 8 người | 64 giờ công/ca, 80 m²/ca, cần 5 ca, muộn 1 ca | Xem dự trữ và quan hệ kế tiếp trước khi kết luận trễ toàn dự án |
| Bổ sung 2 người trong 4 ca | 80 giờ công/ca, 100 m²/ca, cần 4 ca. Cần thêm 64 giờ công trong bốn ca đầu so với phương án giữ người | Chặn nếu tổ nguồn đã kín lịch, thiếu tay nghề, giới hạn mặt bằng dưới 10 người hoặc chưa rõ thời điểm huy động. Chưa kết luận chi phí khi thiếu đơn giá |
| Dời một công việc còn dự trữ để điều 2 người | Tính lại lịch của cả hai mũi, ghi thay đổi dự trữ, mốc bàn giao và giờ công trùng | Chỉ trình khi công việc bị dời vẫn thỏa ràng buộc. Nếu không có phương án đáp ứng, liệt kê điều kiện phải thay đổi để PM quyết định |

**Kiểm tối ưu.** Giữ nguyên phần đã thực hiện. Khóa lịch, quan hệ, khu vực, kỹ năng, điều kiện chờ, công suất và mốc bắt buộc. Chạy từng mục tiêu `finish`, `cost` hoặc `peak` theo [đặc tả](../schemas/tools.json). So với phương án gốc, nêu phương án bị loại và lý do. Chạm giới hạn tìm kiếm thì ghi “chưa chứng minh tối ưu”. Không ghi ngược vào MPP. Nếu kết quả Hub lệch Project, kiểm lịch, phân công, quan hệ và tùy chọn lập lịch trước khi chọn số báo cáo.

## 5. Bàn giao và kiểm lại

- **Cuối ca** giao `daily-progress.csv` cho hiện trường và QS. Ghi TaskUID, BOQ, vị trí, ca, đơn vị, lũy kế, chờ kiểm, số phiếu và dòng trùng.
- **Giao ban tuần** giao `Controls-W30.xlsx` gồm tổng quan, đường cong kế hoạch/thực hiện/nghiệm thu, mốc và đường găng, biểu đồ nhân lực theo tổ, bảng dự báo, phương án và danh sách vướng mắc. Mỗi chỉ số có nguồn và ngày chốt. Mở lại Excel, thay một dòng mẫu, làm mới và so tay ít nhất một công việc, một tổ và một tổng tuần.
- **Trình điều chỉnh** giao `schedule-delta.csv` với TaskUID, giá trị trước/sau, lý do, nguồn, người kiểm, trạng thái và `decisions.json`. Kỹ sư tiến độ áp dụng bản được duyệt trên bản thử rồi xuất lại để đối chiếu. Kiểm một việc bị chặn, một ca quá tải, một bản sửa có UID thay đổi và một công việc đã hoàn tất. Lần chạy thứ hai trên cùng dữ liệu không cộng lại nhật ký.
- **Phạm vi từng đợt.** 0.18 chạy thử một tuần Excel và một bảng xuất Project. 0.19–0.21 nối tổ đội, QA/QC, kho và QS. 0.22 so sánh lịch, nguồn lực và phương án. 0.26 kiểm xuyên suốt. Chỉ công nhận tương thích với MS Project hoặc Excel desktop sau khi mở, đọc lại đúng phiên bản và đối chiếu trên máy thử.

<a id="period-audit"></a>
## 6. Bổ sung đề xuất cho 0.29.0 · Đối chiếu hai kỳ

[R18 và các lệnh đang có](roles-management-plan.md#audit-18) · [Các trường đầu vào của bản hiện tại](pc-inputs.md) · [Rủi ro và lựa chọn phương án](schedule-options.md) · [Mốc 0.29.0](history/implementation-027-035.md#v0-29)

**Việc đầu tiên sau khi nhận dữ liệu** là xác định bộ tuần này chứa toàn bộ lịch sử hay chỉ có phần phát sinh. Đối chiếu tiếp ngày chốt, lịch làm việc và mã đường cơ sở. Khi chưa rõ phạm vi, chỉ báo cáo số liệu có chứng từ trong kỳ.

Ở **v0.26.0**, `project_schedule_import` đọc được bảng công việc theo cấu trúc quy định và phần Tasks của XML theo [bộ đọc](../servers/pc_sources.py). Các bảng khác theo dạng đã khai. Chưa đọc trực tiếp MPP và chưa tự dựng đầy đủ quan hệ, lịch và phân công từ XML. Mẫu sổ nhiều trang ở mục 2 mô tả sản phẩm mong muốn. Không đưa nguyên một sổ bất kỳ vào bộ đọc một bảng rồi coi các trang còn lại đã được nhập.

### Công việc và thứ tự dự kiến

| Lúc nhận việc | Lệnh và dữ liệu | Điều cần thấy sau bước này |
|---|---|---|
| Chốt phạm vi | Dùng `project_schedule_import` riêng cho từng lần xuất. Lưu phiên bản phần mềm, mã dự án, múi giờ, ngày chốt, lịch, BaselineID, TaskUID, WBS và bảng chuyển mã | Danh sách việc có thể nối, việc đổi mã, tách, gộp, đổi đường cơ sở hoặc chưa rõ. Không nối chỉ bằng tên việc hoặc số dòng |
| Nhập khối lượng | Giữ số lượng được giao, BOQ, nhật ký, biên bản, mã chứng từ, dòng và lần sửa. Mỗi nguồn phải khai phạm vi lịch sử | Có thể phân biệt phiếu đã dùng, phiếu thay thế và phát sinh mới. Công việc khác đơn vị, phạm vi hoặc cơ sở đo bóc phải tách riêng |
| So hai kỳ | Đề xuất skill `project-period-review` và lệnh mới `project_controls_reconcile_periods`. Dùng bản chốt trước, lịch hiện tại, dòng phát sinh, phiếu thay thế và bảng nối UID đã xác nhận. Tạo gói lịch sử có thể truy ngược | Số đầu kỳ + phát sinh trong kỳ + điều chỉnh hồi tố = số cuối kỳ. Kiểm riêng phần làm mới, làm lại và nghiệm thu. Nếu đã nhập toàn lịch sử thì dùng kỳ trước để so chéo, không cộng thêm lần nữa |
| Tính khối lượng và nhân lực | Dùng gói lịch sử đã kiểm cho `progress_quantity_track`, sau đó `labor_capacity_review` và `schedule_update_review`. Mỗi bước nhận mã kết quả đúng lần chạy | Phân biệt người, giờ công, ca máy và năng suất. Ghi việc chưa có đủ giờ công để tính năng suất. Giữ riêng phần thực hiện chưa được nghiệm thu |
| So phương án | Dùng `schedule_import` và `schedule_cpm` cho mạng kế hoạch phần còn lại, `planning_lookahead` cho việc ngắn hạn. Nối bằng mã việc, ngày dữ liệu và lịch. Khi đủ giả thiết, gọi `schedule_risk` và `schedule_optimize` | Lưu lịch cơ sở và từng kịch bản, thời hạn, chi phí, đỉnh nhân lực, phần việc chưa thể bố trí và giả định. Không dùng mã lịch của hai bộ nhập thay cho nhau |
| Trình họp tuần | Giữ 4 kết quả cùng kỳ cho `project_controls_report`. Đề xuất thêm tham chiếu báo cáo đối chiếu kỳ, bản so kịch bản và các quyết định sau họp | Bảng Excel có số tổng và liên kết tới dòng, biểu đồ lũy kế, biểu đồ nhân lực ngày, danh sách vướng mắc, bảng đề nghị thay đổi và người nhận. PM quyết định trên hồ sơ đã được kiểm |

### Các ca bổ sung cần qua

- **W30 → W31** · Cùng phạm vi 1.000 m², W30 làm 600 và nghiệm thu 540. W31 thêm 100 và 90. Cuối W31 đã làm 700, nghiệm thu 630, còn thi công 300, chờ nghiệm thu 70 m². Nhập toàn bộ lịch sử hoặc chỉ nhập phát sinh có kèm bản chốt hợp lệ phải cho cùng số. Thiếu lịch sử thì chưa kết luận còn 900 m².
- **Sửa hồi tố** · Trên cùng ca, thay phiếu đã nằm trong 600 từ 120 xuống 115 m². Số đầu kỳ theo báo cáo cũ vẫn 600. Cột điều chỉnh là −5. Cuối kỳ 695, chờ nghiệm thu 65 và còn thi công 305 m². Không thay 630 m² nghiệm thu khi không có biên bản thay thế. Nạp lại phiếu không trừ thêm.
- **Đổi lịch và nguồn lực** · Dùng riêng [tuyến bàn giao số 4](professional-acceptance.md). Đối chiếu đỉnh nhân lực 6 → 4 người và ngày dự báo hoàn thành 28 → 29 khi dời mũi. Không coi giảm đỉnh nhân lực là rút ngắn tiến độ. Chạy lại cùng dữ liệu, lịch và hạt giống để kiểm kết quả rủi ro.
- **Ngoài phạm vi bộ tính hiện tại** · [Mạng kịch bản](schedule-options.md) hiện giới hạn một ca mỗi ngày làm việc, liên kết kết thúc – bắt đầu và độ trễ không âm. Thử lịch nhiều ca, hai lịch khác nhau và liên kết bắt đầu – bắt đầu. Trước khi hỗ trợ đủ, phải báo rõ phần không tính được. Không âm thầm đổi quan hệ hoặc bỏ ngày nghỉ.

Khi có bản sao thử và người lập tiến độ, đối chiếu trên MS Project và Excel đúng phiên bản. Kiểm chéo một việc hoàn thành, một việc dở dang, một việc bị giữ mặt bằng, các dòng thay đổi sau chốt và mốc kết thúc. Chỉ đưa bản nháp thay đổi cho người có thẩm quyền. Không ghi ngược MPP.
