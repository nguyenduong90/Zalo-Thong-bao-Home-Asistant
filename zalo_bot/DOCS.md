# Hướng dẫn Zalo Bot Việt

## Ghép lần đầu

1. Tạo bot qua [Zalo Bot Manager](https://bot.zapps.me/en/docs/create-bot/). Chọn một bot chưa gắn webhook và chưa dùng ở nơi khác.
2. Vào **Cấu hình** của ứng dụng. Dán token của bot vào `bot_token`. Tạo chuỗi bí mật ngẫu nhiên 16–64 chữ cái ASCII và chữ số cho `pairing_code`. Không dùng số điện thoại, token hay mật khẩu tài khoản làm mã.
3. Để `timezone` là `Asia/Ho_Chi_Minh` nếu ở Việt Nam. Có thể để `entities` trống. Bỏ trống `agent_id` để tắt AI. Lưu và khởi động.
4. Khi nhật ký hiển thị “Chờ ghép”, nhắn riêng `/ghep MA_CUA_BAN` với mã thật trong vòng 10 phút. Chỉ tài khoản đầu tiên nhập đúng mới được ghép. Giữ nguyên mã trong cấu hình sau khi ghép. Hết hạn thì thay mã mới, lưu và khởi động lại.
5. Nhắn `menu`, `ping`, `giờ`, `danh sách` hoặc `trạng thái`. Có thể gõ không dấu.

**Chuyển chủ** — Thay mã ghép bằng một chuỗi mới và khởi động lại. Sau khi xác minh bot, ứng dụng xóa liên kết cũ trước khi nhận tin. Nếu mất điện thoại, dừng ứng dụng ngay, thu hồi token bị lộ và đổi cả mã ghép. Khôi phục bản sao lưu có thể khôi phục chủ cũ.

## Khai báo thiết bị

Mở **Công cụ dành cho nhà phát triển → Trạng thái** để tìm ID. Trong phần cấu hình ứng dụng, giữ nguyên token và mã ghép. Chỉ sửa mục `entities` theo mẫu và thay các ID bằng các thiết bị có thật. Mỗi tên nên ngắn, duy nhất và tránh trùng tên lệnh.

```yaml
entities:
  - name: Độ ẩm
    entity_id: sensor.do_am_phong
    kind: value
  - name: Điện lưới
    entity_id: sensor.dien_luoi_tong
    kind: counter
  - name: Quạt
    entity_id: switch.quat
    kind: switch
```

Lưu và khởi động lại ứng dụng. Nhắn `xem độ ẩm`, `điện lưới hôm qua` hoặc `quạt hôm nay`. Hỏi tiếp `còn hôm kia?`. Danh sách tối đa 20 thiết bị thuộc sensor, binary_sensor, light, switch hoặc fan.

| Loại | Cách đọc lịch sử |
| --- | --- |
| `value` | Giá trị nhỏ nhất và lớn nhất trong các mẫu số |
| `counter` | Giá trị cuối trừ giá trị đầu, phù hợp với công tơ tăng liên tục. Nếu bộ đếm giảm, bot báo để kiểm tra |
| `switch` | Cộng thời gian ở trạng thái on, tính theo phút |

Lịch sử cần **Recorder** lưu thiết bị. Một ngày tính từ 00 giờ theo múi giờ đã chọn đến trước 00 giờ ngày sau, hoặc đến hiện tại cho hôm nay. Bot hỗ trợ hôm nay, hôm qua và hôm kia. Không dùng công tơ đặt lại mỗi ngày. Bot sẽ báo khi thiếu mẫu đầu kỳ hoặc gặp trạng thái không khả dụng. Khoảng mất kết nối không được Recorder ghi nhận vẫn có thể làm sai thống kê. Không dùng kết quả để tính hóa đơn.

## Tạo thông báo tự động

Trong **Công cụ dành cho nhà phát triển → Hành động**, tìm “Write data to app stdin” hoặc `hassio.app_stdin`. Chọn **Zalo Bot Việt** rồi chuyển sang YAML để xem đúng mã ứng dụng. Chạy thử một trong hai mẫu theo phiên bản Home Assistant.

```yaml
action: hassio.app_stdin
data:
  app: f09d7bdb_zalo_bot_viet
  input:
    message: "Kiểm tra Zalo lúc {{ now().strftime('%H:%M') }}"
```

Trên phiên bản cũ có hành động `hassio.addon_stdin`, dùng mẫu này.

```yaml
action: hassio.addon_stdin
data:
  addon: f09d7bdb_zalo_bot_viet
  input:
    message: "Đã nhận tin thử"
```

Nếu cài cục bộ, mã thường là `local_zalo_bot_viet`. Trình chọn ứng dụng là cách kiểm tra chắc chắn nhất.

Trong [thư mục ví dụ](https://github.com/nguyenduong90/Zalo-Thong-bao-Home-Asistant/tree/main/examples), mở `door.yaml` hoặc `morning.yaml`. Sao chép **một** mẫu vào **Cài đặt → Tự động hóa và ngữ cảnh → Tạo tự động hóa → ⋮ → Sửa bằng YAML**. Đổi ID thiết bị, mã ứng dụng và lưu. Kiểm tra bằng **Chạy hành động**. Khi thử cảm biến cửa, hãy xác nhận trạng thái mở là `on`.

Nếu đang chuyển từ Pyscript, tạo một script bằng nội dung `script.yaml`. Đặt ID script là `script.zalo_gui_tin`. Trong mỗi tự động hóa cũ, thay lời gọi `pyscript.zalo_gui_tin` bằng đoạn sau và giữ mẫu tin của bạn.

```yaml
action: script.zalo_gui_tin
data:
  message: "Nội dung thông báo"
```

Hành động stdin chỉ xác nhận dữ liệu được chuyển cho ứng dụng. Hãy kiểm tra nhật ký và điện thoại để xác minh Zalo đã nhận. Không có hàng đợi bền vững khi mất mạng. Mỗi thông báo tối đa 8.000 ký tự và được tách thành nhiều tin nếu dài.

## Hội thoại với Gemini hoặc Assist

Thiết lập tác nhân hội thoại trong Home Assistant trước. Thử hành động `conversation.process` và chọn tác nhân mong muốn. Chuyển sang YAML, chép giá trị `agent_id` sang cấu hình ứng dụng, ví dụ `conversation.google_ai_conversation` nếu đó là ID thực tế. Khởi động lại rồi nhắn `/ai Hôm nay là thứ mấy?`. Dùng `/ai` cho cả câu hỏi tiếp theo. Ngữ cảnh trong bộ nhớ hết hạn sau 15 phút không tương tác hoặc khi nhắn `làm mới`. Không tự chuyển câu hỏi ngoài danh sách sang AI.

## Quyền và bảo mật

- [API của Supervisor](https://developers.home-assistant.io/docs/apps/communication/) cấp quyền quản trị Home Assistant cho ứng dụng. Mã dùng proxy nội bộ để đọc trạng thái, lịch sử và gọi hội thoại. Không cần token dài hạn, mở cổng ngoài hoặc gắn thư mục cấu hình của Home Assistant.
- Token và mã ghép nằm trong cấu hình ứng dụng. Tệp `/data/owner.json` chứa ID riêng và giá trị băm gắn với bot và mã ghép. Bảo vệ bản sao lưu, lịch sử chat và quyền quản trị. Không đăng ảnh cấu hình, URL API chứa token hoặc nội dung tin nhắn lên GitHub.
- Tin nhắn đi qua Zalo. Nếu bật AI, câu sau `/ai` được gửi tới tác nhân đã chọn, có thể qua dịch vụ đám mây có phí và có thể điều khiển thiết bị theo quyền của tác nhân. Tắt quyền điều khiển hoặc chỉ chia sẻ thiết bị cần thiết với tác nhân. Danh sách `entities` không giới hạn quyền của tác nhân hay nội dung automation.
- Nếu cần kênh liên tục, xem [khuyến nghị về webhook](https://bot.zapps.me/en/docs/apis/getUpdates/). Phiên bản này dùng polling cục bộ, không tự đăng ký, thay đổi hay xóa webhook.

## Xử lý sự cố

| Hiện tượng | Cách kiểm tra |
| --- | --- |
| Kho không hiện | Kiểm tra URL, làm mới cửa hàng và xác nhận máy có Supervisor, CPU amd64 hoặc aarch64 |
| Không khởi động | Kiểm tra mã ghép, token, múi giờ, ID thiết bị và tên không trùng |
| 401, 403 | Kiểm tra token và quyền bot trong Zalo Bot Manager |
| 409 hoặc không nhận tin | Kiểm tra webhook, Pyscript và chương trình khác đang nhận tin cùng bot. Không xóa webhook của dịch vụ đang dùng |
| 429 | Tần suất quá cao. Giảm số tin và kiểm tra hạn mức của Zalo |
| Chủ không nhận tin | Kiểm tra đúng cuộc trò chuyện riêng, mã ứng dụng, nhật ký, kết nối mạng và trạng thái ghép |
| Thiếu lịch sử | Kiểm tra Recorder, múi giờ và biểu đồ lịch sử của thiết bị |

## Kiểm tra sau khi cài

- Ghép bằng chat riêng và nhắn `ping`. Kiểm tra nhóm và tài khoản khác không được trả lời.
- Gửi mẫu stdin, kiểm tra chỉ chủ nhận tin. Khởi động lại và xác nhận vẫn nhận được tin.
- So sánh số đo với trang Trạng thái và lịch sử trên Home Assistant. Thử mất kết nối với cảm biến thử nghiệm.
- Nếu quay lại Pyscript, dừng ứng dụng trước khi chạy lại bộ nhận cũ. Tắt các automation liên quan trước khi gỡ ứng dụng.

[Giấy phép MIT và mã nguồn](https://github.com/nguyenduong90/Zalo-Thong-bao-Home-Asistant)
