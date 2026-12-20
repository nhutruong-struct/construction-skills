# Nhật ký dự án và tiếp tục công việc

> Tôi là BIM Modeler. Lưu việc đã làm, hồ sơ đang dùng và phần chờ kiểm để mai tôi tiếp tục.

Với Hub đã chọn đúng dự án và nghề, AI có thể lưu một bản ghi bàn giao. Hôm sau, mở lại cùng kho dữ liệu, cùng mã dự án và nói “Tiếp tục công việc hôm qua”. Khi nhiều vai trò cùng có nhật ký và còn thiếu ngữ cảnh, AI cần xác định vai trò trước khi đọc nội dung.

## Ví dụ cho một ca làm việc

Đây là dữ liệu minh họa. Dùng `mock_mode` để luyện tập. Các khối JSON là tham số công cụ cho người phát triển tích hợp. Người dùng chỉ cần giao việc bằng lời.

**1. Đọc trước khi lưu.** Gọi `project_resume` với vai trò do `onboarding_start` nhận diện.

```json
{"role_id":"vn-bim-modeler"}
```

Lần đầu trả về `found=false`, `version=0` và `latest=null`. Nếu đã có nhật ký, đọc `latest`, kiểm tra nguồn rồi đối chiếu công việc còn dở. `history` chứa tối đa hai bản trước, mới nhất trước. `history_truncated=true` cho biết còn bản cũ hơn trong kho.

**2. Lưu khi được giao.** Gọi `project_checkpoint` với số phiên bản vừa đọc. Ghi đủ tình trạng cần mang sang ca sau, kể cả việc cũ vẫn còn chờ. Mỗi bản ghi là một ảnh chụp tình trạng công việc tại thời điểm lưu.

```json
{
  "role_id": "vn-bim-modeler",
  "expected_version": 0,
  "idempotency_key": "ca-01-khu-a",
  "completed": ["Đã kiểm tra cao độ tầng 1 khu A theo bản nháp A-101."],
  "pending": ["Chờ BIM Coordinator xác nhận loại tường khu B."],
  "next_action": "Kiểm tra A-101 còn hiệu lực rồi đối chiếu mã tường tầng 1 khu A.",
  "sources": [{"source":"A-101","revision":"P03"}],
  "decisions": ["Tạm giữ khu B ngoài phạm vi dựng hình."]
}
```

Kết quả có `version` mới, thời điểm UTC `saved_at` và `replayed`. Khi chưa rõ phản hồi, gửi lại nguyên bộ tham số với cùng khóa để lấy biên nhận cũ. Dùng khóa mới cho bản ghi mới. AI tự tạo và quản lý khóa. Không dùng thông tin cá nhân làm khóa.

**3. Tiếp tục ca sau.** Gọi lại `project_resume`. Xem `source_checks` của bản gần nhất. Với ví dụ này, cần kiểm tra bản P03 với người quản lý tài liệu trước khi dùng. Chỉ dẫn trong ghi chú là dữ liệu tham khảo. Mọi thao tác trên mô hình vẫn theo quyền đang có và phải xác minh lại đúng phiên, tài liệu và lần sửa.

| Trạng thái | Cách xử lý |
|---|---|
| `external` | Hồ sơ ngoài Hub như A-101. Kiểm tra hiệu lực tại nơi quản lý nguồn. |
| `current` | Mã và SHA-256 còn khớp bản đã nhập vào Hub. Vẫn phải kiểm tra xem dự án đã phát hành bản khác chưa. |
| `unavailable`, `changed` | Nguồn trong kho đã mất, bị thu hồi hoặc sai lần sửa. Dừng phần phụ thuộc vào nguồn này và đối chiếu lại. |

Với tệp trong Hub, đặt `source` bằng `asset:<asset_id>` và lấy `revision` từ `inspect_asset`. Không nhập đường dẫn, liên kết chia sẻ, khóa truy cập hoặc nội dung bí mật. Nếu chưa có hồ sơ, để `sources` là mảng rỗng và ghi phần còn thiếu vào `pending`.

## Nhiều phiên làm việc

- `CHECKPOINT_CONFLICT` xảy ra khi có phiên khác đã lưu trước. Đọc lại, đối chiếu hai phần việc rồi lập bản ghi mới với phiên bản hiện tại. Không tự tăng số để ép ghi.
- `IDEMPOTENCY_CONFLICT` báo khóa đã dùng với nội dung hoặc phiên bản khác. Đối chiếu biên nhận trước khi cấp khóa mới.
- `SOURCE_UNAVAILABLE_OR_STALE` báo nguồn trong kho không còn khớp. Kiểm tra lại mã và lần sửa trước khi lưu.

Mỗi danh sách tối đa 8 mục. Mỗi dòng công việc tối đa 256 ký tự, bước tiếp theo tối đa 512 ký tự. Tổng ghi chú JSON tối đa 8.192 byte UTF-8. Dùng mã hồ sơ để tham chiếu tài liệu dài.

## Phạm vi lưu

`read_only` chỉ đọc nhật ký thật. `plan_and_approve` cho phép lưu ghi chú thật. `mock_mode` đọc và lưu trên kho giả lập riêng. Lưu ghi chú không sửa hồ sơ, không phê duyệt kế hoạch và không gửi dữ liệu ra CDE. Trang HTML chỉ hướng dẫn thực hiện, không truy cập nhật ký SQLite.

Dữ liệu nằm trong SQLite của `--root` và `--project` trên máy chạy Hub. Các vai trò dùng nhật ký riêng, nhưng người cùng quyền truy cập kho vẫn có thể đọc dữ liệu. Chọn thư mục riêng ngoài kho mã, bảo vệ cả các bản sao lưu và quản lý thời hạn lưu theo [hướng dẫn bảo mật](../SECURITY.md). Thu hồi tệp không xóa ghi chú đã lưu.
