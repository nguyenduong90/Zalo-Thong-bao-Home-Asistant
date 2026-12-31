# Zalo - Thông báo - Home Asistant

**Zalo Bot Việt** · Ứng dụng cộng đồng cho Home Assistant OS · Bản thử nghiệm 0.1.0 · [MIT](LICENSE)

Nhận thông báo cửa mở quá lâu, xem độ ẩm hoặc so sánh điện năng giữa hai ngày ngay trong cuộc trò chuyện riêng với bot. Ứng dụng dùng Zalo Bot API chính thức. Bạn không cần nhập mật khẩu Zalo cá nhân, tạo token dài hạn của Home Assistant hay cài Pyscript.

[![Thêm kho vào Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnguyenduong90%2FZalo-Thong-bao-Home-Asistant)

[Hướng dẫn chi tiết](zalo_bot/DOCS.md) · [Thông báo cửa mở](examples/door.yaml) · [Bản tin buổi sáng](examples/morning.yaml) · [Gửi từ script](examples/script.yaml)

## Cài trong 5 bước

1. Trên Zalo, tìm OA **Zalo Bot Manager**, chọn **Create bot**. Đặt tên bắt đầu bằng `Bot`, hoàn tất các mục bắt buộc và lưu token được gửi riêng. [Xem hướng dẫn của Zalo](https://bot.zapps.me/en/docs/create-bot/).
2. Bấm nút thêm kho ở trên rồi xác nhận trong Home Assistant. Nếu nút không mở được, vào **Cài đặt → Ứng dụng (Add-ons) → Cửa hàng → ⋮ → Kho lưu trữ** và thêm địa chỉ sau.

   ```text
   https://github.com/nguyenduong90/Zalo-Thong-bao-Home-Asistant
   ```

3. Tìm **Zalo Bot Việt** và bấm **Cài đặt**. Home Assistant tự dựng ứng dụng từ mã nguồn trên máy của bạn. Lần đầu có thể mất vài phút. Hỗ trợ `amd64` và `aarch64` có Supervisor. Home Assistant Container độc lập không có cửa hàng này.
4. Vào **Cấu hình**. Điền `bot_token` rồi tự tạo `pairing_code` ngẫu nhiên dài 16–64 ký tự gồm chữ cái không dấu và số. Giữ nguyên các mục còn lại. Lưu, bấm **Khởi động** và xem **Nhật ký**.
5. Khi thấy “Chờ ghép”, trong vòng 10 phút hãy nhắn riêng cho bot `/ghep MA_CUA_BAN`. Thay phần sau dấu cách bằng mã vừa tạo. Khi nhận được “Ghép thành công”, nhắn `ping` rồi `menu`. Bật **Khởi động cùng hệ thống** nếu muốn.

> Dùng bot riêng cho mỗi hệ thống. Nếu bot đang chạy bằng Pyscript hoặc chương trình khác, thử với bot mới trước. Hai chương trình dùng chung token có thể nhận mất tin của nhau. Ứng dụng không tự gỡ webhook.

## Gửi thử từ Home Assistant

Vào **Công cụ dành cho nhà phát triển → Hành động → Chế độ YAML**. Dán đoạn sau và bấm thực hiện. Kiểm tra tin trên điện thoại.

```yaml
action: hassio.app_stdin
data:
  app: f09d7bdb_zalo_bot_viet
  input:
    message: "Home Assistant đã kết nối với Zalo."
```

Mã ứng dụng ứng với URL kho ở trên. Nếu cài qua bản sao, chọn lại **Zalo Bot Việt** trong giao diện. Phiên bản Home Assistant cũ có thể dùng `hassio.addon_stdin` với khóa `addon` thay cho `app`. [Xem cả hai mẫu](zalo_bot/DOCS.md).

## Hỏi số liệu bằng tiếng Việt

Sau khi [khai báo các thiết bị](zalo_bot/DOCS.md#khai-báo-thiết-bị), bạn có thể thử các câu sau.

| Nhắn riêng | Bot trả về |
| --- | --- |
| `trạng thái` | Trạng thái các thiết bị đã khai báo |
| `xem độ ẩm` | Số đo và đơn vị hiện tại |
| `điện lưới hôm qua` | Mức tăng của công tơ tích lũy |
| `còn hôm kia?` | Cùng thiết bị, lùi thêm một ngày |
| `so sánh độ ẩm hôm qua và hôm kia` | Thấp nhất và cao nhất từng ngày |
| `quạt hôm nay` | Tổng thời gian bật ước tính |
| `/ai Tóm tắt giúp tôi…` | Gọi tác nhân hội thoại đã bật trong cấu hình |
| `làm mới` | Xóa ngữ cảnh hội thoại cục bộ |

## Trước khi dùng lâu dài

- Một bot chỉ ghép với một tài khoản. Tin nhóm, bot khác và người lạ bị bỏ qua. Lệnh tra cứu chỉ đọc các thiết bị bạn khai báo.
- Ứng dụng có quyền quản trị qua API Home Assistant. Trợ lý AI mặc định tắt. Nếu bật, quyền của trợ lý có thể rộng hơn danh sách tra cứu. Xem [quyền và bảo mật](zalo_bot/DOCS.md#quyền-và-bảo-mật).
- Bản này dùng [getUpdates](https://bot.zapps.me/en/docs/apis/getUpdates/) cho chạy thử cục bộ. Zalo khuyến nghị webhook khi vận hành chính thức. Có thể mất tin khi gián đoạn. Luôn giữ kênh dự phòng cho cảnh báo quan trọng.
- Chỉ đọc cảm biến đã có trong Home Assistant. Không kèm nguồn số liệu thủy văn, tài khoản, token, lịch chốt điện hoặc mã thiết bị của nhà riêng.

## Kiểm thử và đóng góp

Dùng Python 3.12. Chạy từ thư mục gốc của kho.

```sh
python -m pip install PyYAML tzdata
python -m unittest discover -s tests -v
docker build -t zalo-bot-viet ./zalo_bot
```

Các bài kiểm thử dùng dữ liệu mô phỏng. Để kiểm tra thực tế, làm theo [danh sách nghiệm thu](zalo_bot/DOCS.md#kiểm-tra-sau-khi-cài). Khi báo lỗi, chỉ gửi phiên bản Home Assistant, phiên bản ứng dụng và mã lỗi đã ẩn thông tin cá nhân.

Tác giả [nguyenduong90](https://github.com/nguyenduong90). Dự án cộng đồng độc lập với Zalo và Home Assistant.
