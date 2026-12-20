# Nhận việc cùng AI

Nếu người dùng đã biết nhiệm vụ, xem [cách điều phối theo yêu cầu](work-router.md). Với BIM Modeler, theo [phiếu kiểm sáu bước](bim-modeler.md). Khi người dùng muốn lưu và làm tiếp hôm sau, xem [nhật ký dự án](project-memory.md). Thẻ JSON của trang và nhật ký của Hub là hai phương thức lưu độc lập.

**Mở [trang nhận việc](../index.html) và giới thiệu nghề của bạn.** Chỉ cần một câu ngắn như “Em làm QS thầu phụ”. Nếu nghề còn mơ hồ, trả lời câu hỏi phân biệt đầu việc. Khi đã chọn đúng vị trí, xác định một sản phẩm cụ thể cần giao và người sẽ kiểm tra nó.

> Tôi mới phụ trách BIM. Tôi được giao kiểm tra va chạm. Chưa có mô hình của dự án, hãy cho tôi làm thử một việc và đợi tôi trả lời trước khi sửa.

Nếu dùng AI có hỗ trợ Agent Skills, xem [skill nhận việc](../skills/vn-role-start/SKILL.md). Có thể tra [sổ tay nghề](vi-roles.md) nếu muốn so sánh trách nhiệm giữa các vị trí.

## 1. Đi từ nhận bàn giao tới làm được việc

| Khi nào | Mở hướng dẫn | Kết thúc bước khi có |
|---|---|---|
| Ngày đầu hoặc đổi dự án | [Nhận vai trò](../skills/vn-role-start/SKILL.md) | Bên tham gia, người giao việc, việc cần làm, quyền còn thiếu, lịch học việc |
| Nhận thư mục, nghe bàn giao miệng hoặc chưa có gì | [Rà bàn giao](../skills/vn-handover-audit/SKILL.md) | Danh sách hồ sơ dùng được, bản lỗi thời, việc cũ cần kiểm, ai giải đáp và việc vẫn làm được |
| Tập xử lý một việc | [Làm việc đầu tiên](../skills/vn-first-assignment/SKILL.md) | Một dòng bài tập đã sửa và một bản nháp thật riêng biệt chờ kiểm |
| Cuối ngày hoặc hết ca | [Chốt việc](../skills/vn-shift-review/SKILL.md) | Kết quả có nguồn, phần chưa rõ, người nhận, hạn và lời nhắc phiên tiếp |
| Đã có phản hồi từ người kèm | [Đánh giá theo đầu việc](../skills/vn-role-readiness/SKILL.md) | Bằng chứng, lỗi cần luyện, phạm vi đề xuất giao và bước kiểm của người có thẩm quyền |

Các mốc 1, 7, 30, 60, 90 ngày là gợi ý theo dõi học việc. Có thể chuyển thẳng vào bước cần dùng. Nếu đã có bản làm dở, bắt đầu bằng việc soát bản đó. Khi chuyển công ty, công trường hoặc gói thầu, xác nhận lại quy trình và thẩm quyền.

## 2. Dùng với ứng dụng AI bất kỳ có thể đọc văn bản

**Không cần mở terminal để học việc.** Trang [nhận việc](../index.html) cho phép tra nghề, lấy nội dung hướng dẫn để chuyển sang chat và tải gói `vn-nhan-viec.zip`. Gói tải về là một Agent Skill tổng hợp, có hướng dẫn từng nghề và mẫu CSV. Danh mục của Hub MCP tách riêng 49 skill để ứng dụng truy xuất từng phần. Giữ sổ luyện tập tách riêng sổ công việc. Chỉ chia sẻ trích đoạn hồ sơ được phép sử dụng.

Nếu ứng dụng đã kết nối [Hub MCP](mcp-wire.md), hãy nói tên nghề bằng lời tự nhiên. Công cụ `onboarding_start` xác định vị trí hoặc trả câu hỏi làm rõ. AI giữ vai trò đã chọn cùng tiến độ trong hội thoại rồi gọi `onboarding_step` theo nhu cầu. Tám bước là nhận việc, rà nguồn, luyện tập, phản hồi, lập nháp, kiểm, bàn giao và đánh giá. Người đã có việc thật có thể chuyển thẳng sang lập nháp khi đủ hồ sơ.

Nếu muốn làm việc ở dòng lệnh, dùng Python 3.13 từ thư mục gốc. Các lệnh dưới đây dùng thư viện chuẩn, đọc gói tại máy và chạy ngoại tuyến.

```shell
python -m servers.start "Tôi là QS"
python -m servers.start "Tôi là QS" --step practice
python -m servers.start vn-quantity-surveyor --stage practice
```

Hai lệnh đầu lần lượt hiện bước đầu tiên và bài tập. Lệnh cuối in tài liệu Markdown đầy đủ theo gói nghề. Để tạo tài liệu cục bộ, chọn tên mới và dùng chuyển hướng như ví dụ PowerShell dưới đây.

```powershell
python -m servers.start vn-site-engineer --stage handover | Out-File -FilePath .\nhan-viec.md -Encoding utf8 -NoClobber
```

Với mã nghề và `--stage`, chọn một trong năm gói `start`, `handover`, `practice`, `review` hoặc `readiness`. [Ví dụ cho QS](../examples/qs-first-assignment.md) chỉ đưa đề khi chọn giai đoạn thực hành. Lời giải nằm ở bước `feedback`, chỉ dùng sau khi đã thử. Khi dùng MCP, ứng dụng chủ cần giữ đúng trình tự này. Xem [hai ca mỗi nghề](acceptance.md).

### Khi được giao kiểm tra hồ sơ trong Autodesk

Đã có mô hình được phép dùng thì xác định đúng bản sao và phạm vi. Ưu tiên RevitBridge hoặc AutoCADBridge của ứng dụng AI. Nói tên hồ sơ và việc cần kiểm, AI sẽ xác minh phiên, đọc tài liệu và báo lại kết quả mà không yêu cầu nhập mã của Hub. Nếu dùng Navisworks hoặc công ty chọn [Hub và add-in Phase 2](phase2.md), bắt đầu ở chế độ `read_only`.

| Người nhận việc | Đề nghị trong chat | Sản phẩm nháp |
|---|---|---|
| Dựng hình BIM | “Kiểm tra view Revit đang mở và danh sách phần tử tôi đã chọn.” | Mã view, mã phần tử và thông tin cần hỏi lại |
| Triển khai CAD | “Đọc đơn vị bản vẽ AutoCAD hiện hành và liệt kê layer cần rà.” | Danh sách layer, đơn vị và điểm chưa xác nhận |
| Điều phối BIM | “Đọc kết quả đã lưu của một phép kiểm Navisworks. Giữ nguyên kết quả hiện có.” | Mã test, tình trạng từng lỗi và phần cần đối chiếu |

Khi AI chưa thấy kết nối, quay lại bước xác nhận nguồn. Không coi bài tập hoặc kết quả lưu từ lần trước là bằng chứng mới. Với thay đổi thật, lập đề xuất riêng và để người phụ trách kiểm tra trước khi duyệt. Bàn giao kèm mã báo cáo, thời điểm kiểm và phạm vi dữ liệu đã đọc.

## 3. Ví dụ một buổi đầu của QS mới

**Nhân viên** — “Em làm QS thầu phụ, chiều nay phải gửi trưởng nhóm số m³ sàn tầng 4. Em mới có bản Excel kỳ trước.”

**AI nên làm ngay** — “Ta có thể kiểm cột, đơn vị và cách tính của bảng cũ. Em có mã bản vẽ hiện hành, quy tắc trừ lỗ và biên bản lũy kế đến hôm nay chưa? Nếu chưa, mình để số kỳ này trống và lập danh sách xin hồ sơ.”

**Bài tập riêng** — Sàn 420 m², dày 150 mm. Theo giả định của bài này, trừ toàn bộ 20 m² lỗ mở. Lũy kế có xác nhận là 56 m³, kỳ trước 40 m³. Yêu cầu người mới tự tính trước rồi chỉ ra số nào dùng cho kỳ này.

| Hạng mục | Kết quả đúng | Điều cần giải thích lại |
|---|---|---|
| Theo thiết kế | (420 − 20) × 0,15 = 60 m³ | Đổi mm sang m và xác minh cơ sở trừ lỗ |
| Đã xác nhận trong kỳ | 56 − 40 = 16 m³ | Không đưa cả lũy kế vào khối lượng kỳ này |
| Cần đối soát | 60 − 56 = 4 m³ | Chưa đủ dữ kiện để quy là thi công thiếu hoặc đề nghị trả tiền |

**Đổi dữ kiện** — Nếu bản mới đổi lỗ mở, người mới phải nêu nguồn nào cần thay, phần nào cần đo lại, ai xác nhận và vì sao không tự sửa biên bản cũ. Sau đó mở một bản nháp trắng cho dữ liệu thật.

## 4. Chọn phương pháp phù hợp với kinh nghiệm

- **Chưa làm bao giờ** — AI giải thích thuật ngữ, làm mẫu một dòng bằng dữ liệu giả, giao một biến thể rồi chờ người học thử.
- **Chuyển từ công ty khác** — Nhờ AI so mẫu cũ với mẫu mới theo tên trường, đơn vị, revision, thẩm quyền và luồng phê duyệt. Chỉ dùng dữ liệu được phép mang sang.
- **Nhận việc gấp** — Ưu tiên việc sắp đến hạn. Dùng hồ sơ đã kiểm chứng, lập phần còn thiếu thành câu hỏi cho người giao, không ký thay người tiền nhiệm.
- **Đã quen việc** — Yêu cầu AI kiểm chéo trước khi giao, nêu ba rủi ro có dẫn chứng và một tình huống kiểm tra lại. Người hướng dẫn quyết định phạm vi có thể giao tiếp.

Trong nghề hiện trường, bài tập với AI chỉ dùng cho hồ sơ, giao ca, đối chiếu và báo vướng mắc. Đào tạo thực hành, điều kiện an toàn, kiểm tra chuyên môn và quyền thao tác thuộc người phụ trách tại công trường.

## 5. Bàn giao giữa các phiên AI

Dùng thẻ dưới đây khi công cụ không lưu lịch sử hoặc khi cần đổi ứng dụng. Kèm đúng sổ và bản trích được phép dùng. AI mới cần xác nhận lại quyền truy cập và dữ liệu hiện có.

```text
Dự án, bên tham gia, vị trí và gói việc —
Ngày chốt, việc phải giao, người kiểm và hạn —
Nguồn đã đọc, mã và revision —
Đã thực hiện, số nào đã được kiểm —
Việc chờ, người xử lý và chứng cứ còn thiếu —
Điểm người hướng dẫn đã yêu cầu sửa —
Bước đầu tiên phiên tới —
Giới hạn quyền và nội dung chưa được phép phát hành —
```

**Dấu hiệu tiến bộ** là tự tìm đúng nguồn, giải thích được một dòng, nhận ra dữ liệu đổi, biết dừng và bàn giao đúng người. [Sổ đánh giá mẫu](../skills/vn-role-readiness/examples/review.csv) minh họa một việc đã có phản hồi, một việc cần kèm thêm và một việc chưa đủ căn cứ. Không dùng đánh giá của AI để tự quyết định tuyển dụng, quyền ký, nghiệm thu hay vận hành máy.
