# Bot Zalo chuyển tin từ Telegram

Bot cào bài mới từ các kênh Telegram công khai rồi gửi sang bot Zalo (bot tạo bằng Zalo Bot Creator). Chỉ dùng thư viện chuẩn của Python 3.10+, không cần cài thêm gói.

Bot đọc trang xem trước công khai `https://t.me/s/<kênh>`, nên không cần tài khoản hay API key Telegram. Kênh nhóm kín hoặc kênh đã tắt xem trước thì không cào được.

## Cấu hình

| Biến môi trường | Bắt buộc | Ý nghĩa |
|---|---|---|
| `ZALO_BOT_TOKEN` | có | Token bot Zalo (dạng `123456789:abc...`) |
| `TG_CHANNELS` | | Danh sách kênh, cách nhau bằng dấu phẩy: `kenh1,@kenh2,https://t.me/kenh3` |
| `TG_KEYWORDS` | | Chỉ chuyển bài có chứa một trong các từ khoá (không phân biệt hoa thường) |
| `ZALO_CHAT_IDS` | | Mã chat luôn nhận tin, không cần /dangky |
| `ZALO_ADMIN_IDS` | | Mã người dùng được dùng /themkenh, /xoakenh (xem bằng lệnh /id) |
| `CHECK_INTERVAL` | | Số giây giữa hai lần cào, mặc định 300 |
| `SEND_PHOTOS` | | `1` để gửi kèm ảnh của bài |
| `BOT_STATE_FILE` | | File lưu trạng thái, mặc định `zalo_bot_state.json` |

## Chạy

```bash
export ZALO_BOT_TOKEN="123456789:abc..."
export TG_CHANNELS="kenh_tin_ck,kenh_khac"

python3 -m zalo_bot thu kenh_tin_ck   # xem thử 5 bài mới nhất, không gửi Zalo
python3 -m zalo_bot run               # chạy liên tục: nhận lệnh và tự chuyển tin mới
python3 -m zalo_bot once              # cào một lần rồi thoát (dùng với cron)
```

Lần đầu gặp một kênh, bot chỉ ghi nhận bài mới nhất, không gửi lại bài cũ. Từ lần cào sau, mỗi bài mới được gửi cho mọi người đã /dangky và các mã trong `ZALO_CHAT_IDS`.

Chế độ `run` nhận lệnh bằng long polling (`getUpdates`). Nếu bot đang đặt webhook thì phải xoá webhook trước, vì Zalo không cho dùng cả hai cùng lúc.

Để chạy lâu dài, đặt trên một máy chủ luôn bật (VPS) với `systemd`, `pm2` hoặc `nohup python3 -m zalo_bot run &`.

## Lệnh trong Zalo

| Lệnh | Tác dụng |
|---|---|
| `/dangky` | Nhận tin mới tự động |
| `/huy` | Ngừng nhận tin |
| `/tin [kênh] [số bài]` | Xem bài mới nhất (mặc định 3 bài, tối đa 10) |
| `/kenh` | Danh sách kênh đang theo dõi |
| `/themkenh <kênh>`, `/xoakenh <kênh>` | Quản trị viên thêm, bớt kênh |
| `/id` | Xem mã chat và mã người dùng |
| `/help` | Trợ giúp |

## Kiểm thử

```bash
python3 -m unittest tests.test_zalo_bot -v
```
