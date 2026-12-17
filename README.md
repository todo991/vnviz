# VNViz: công cụ xem thị trường chứng khoán Việt Nam

VNViz là website tĩnh, lấy cảm hứng từ Finviz, cho cổ phiếu HOSE, HNX và UPCoM. Dữ liệu lấy từ API công khai của VNDirect (`api-finfo.vndirect.com.vn`).

## Tính năng

| Trang | Đường dẫn | Nội dung |
|---|---|---|
| Tổng quan | `#tong-quan` | Chỉ số, bản đồ HOSE thu nhỏ, độ rộng thị trường, nhóm ngành, tín hiệu, các bảng tăng/giảm và khối ngoại mua/bán ròng |
| Bộ lọc | `#bo-loc` | 24 bộ lọc (định giá, hiệu suất, kỹ thuật, khối ngoại, tín hiệu…), 7 nhóm cột, lưới biểu đồ nhỏ, chép CSV |
| Bản đồ | `#ban-do` | Bản đồ nhiệt (treemap) theo vốn hoá và biểu đồ bong bóng với trục tuỳ chọn |
| Ngành | `#nganh` | Thống kê theo nhóm ngành cấp 2 và cấp 3 |
| Lịch | `#lich` | Cổ tức, phát hành, đại hội cổ đông… nhóm theo ngày |
| Theo dõi | `#theo-doi` | Danh mục theo dõi (lưu trong trình duyệt) và so sánh hiệu suất |
| Chi tiết mã | `#ma-FPT` | Biểu đồ nến từ 2013 (ngày/tuần/tháng, SMA, Bollinger, RSI, MACD, so với VN-Index), khối ngoại, sự kiện, cổ đông lớn |

Quy ước hiển thị: màu bảng điện Việt Nam (tím trần, xanh tăng, vàng tham chiếu, đỏ giảm, xanh lam sàn). Giá tính bằng nghìn đồng, vốn hoá bằng tỷ đồng. Biểu đồ dùng giá đã điều chỉnh.

## Cấu trúc thư mục

```
index.html, app.css, app.js   giao diện (JavaScript thuần, vẽ bằng canvas, không cần build)
lib.js                        hàm tính toán dùng chung: SMA, EMA, RSI, MACD, Bollinger, gộp tuần/tháng, giải mã lịch sử
fetch.py                      tải dữ liệu thị trường hiện tại, 400 phiên gần nhất, sự kiện, cổ đông
fetch_full.py                 tải lịch sử dài nhất (giá từ 2013, khối ngoại từ 2018, chỉ số từ 2017) và xuất CSV
signals.py                    tín hiệu kỹ thuật, khối ngoại, chuẩn hoá sự kiện và cổ đông
history.py                    định dạng lưu lịch sử theo cột, số nguyên
brief.py                      bản tin mỗi phiên (Markdown + Telegram), gửi Telegram khi có token
build_single.py               đóng gói toàn bộ thành một file HTML để chia sẻ
tests/                        kiểm thử Python, Node và trình duyệt
docs/du-lieu-csv.md           mô tả các cột trong file CSV
.github/workflows/update.yml  tự cập nhật hằng ngày
```

Các thư mục sinh ra khi chạy (không đưa vào git): `data/` (dữ liệu cho trang), `data/raw/` (lưu đệm từng tháng), `export/` (CSV nén), `dist/` (file HTML đơn lẻ).

## Chạy trên máy

Cần Python 3.10 trở lên. Các script chỉ dùng thư viện chuẩn, không phải cài thêm gói nào.

```bash
python3 fetch.py          # khoảng 2-3 phút: data/market.json, data/hist/, data/events.json, data/holders/
python3 fetch_full.py     # lần đầu khoảng 20-25 phút, các lần sau vài phút: data/full/ và export/*.csv.gz
python3 -m http.server 8000
# mở http://localhost:8000
```

- `python3 fetch.py extras` chỉ tải lại sự kiện và cổ đông.
- `fetch_full.py` lưu đệm mỗi tháng thành một file trong `data/raw/`. Lần chạy sau chỉ tải lại tháng hiện tại; nếu bị ngắt giữa chừng thì chạy lại sẽ tiếp tục.
- Nếu chưa có `data/full/`, trang vẫn chạy và biểu đồ dùng lịch sử 400 phiên.

### Dashboard một file để chia sẻ

```bash
python3 build_single.py   # tạo dist/vnviz-dashboard.html (khoảng 5-6 MB)
```

File này chứa sẵn giao diện và dữ liệu nén, mở thẳng bằng trình duyệt, không cần máy chủ. Lịch sử biểu đồ trong file là khoảng 1 năm (lịch sử từ 2013 quá lớn để nhúng vào).

## Kiểm thử

```bash
bash tests/run.sh
```

Lệnh này chạy lần lượt:

1. kiểm thử Python (`tests/test_*.py`)
2. kiểm thử Node cho `lib.js` (`tests/*.test.js`, cần Node 18+)
3. smoke test trình duyệt (`tests/smoke.js`, `tests/smoke-extra.js`): mở từng trang, kiểm tra tính năng, không tràn ngang ở màn hình rộng 400px và không có lỗi JS
4. kiểm tra file HTML đơn lẻ (`tests/single.js`)

Bước 3 và 4 cần Playwright (`npm i playwright && npx playwright install chromium`) và cần có dữ liệu trong `data/`.

## Tự cập nhật hằng ngày (GitHub Actions)

Workflow `.github/workflows/update.yml` chạy lúc 15:30 giờ Việt Nam, từ thứ Hai đến thứ Sáu. Workflow làm các việc sau:

1. Chạy kiểm thử Python, sau đó chạy `fetch.py` và `fetch_full.py`. Dữ liệu thô được lưu đệm bằng `actions/cache`, nên chỉ lần đầu là tải toàn bộ.
2. Tạo dashboard một file.
3. Xuất bản trang lên GitHub Pages. Trang gồm cả lịch sử từ 2013, dashboard tải được ở `/vnviz-dashboard.html`.
4. Tải CSV lên Releases:
   - Bản `du-lieu-moi-nhat` luôn được ghi đè bằng dữ liệu mới.
   - Mỗi tháng có thêm một bản `du-lieu-YYYY-MM` để lưu lâu dài.

### Thiết lập một lần

1. **Bật GitHub Pages:** vào Settings → Pages → Build and deployment → Source, chọn **GitHub Actions**.
   - GitHub Pages cho repo riêng tư cần gói GitHub Pro trở lên.
   - Với tài khoản miễn phí thì phải chuyển repo sang công khai. Khi đó trang Pages cũng công khai.
2. **Chạy lần đầu:** vào tab Actions → "Cập nhật dữ liệu" → Run workflow. Lần đầu mất khoảng 30 phút.
3. Nếu đổi giờ chạy, sửa dòng `cron`. Giờ trong `cron` là giờ UTC, tức giờ Việt Nam trừ 7.

Ngày nghỉ lễ mà vẫn rơi vào thứ Hai đến thứ Sáu thì workflow vẫn chạy và tải lại dữ liệu phiên gần nhất, không gây lỗi.

## Nguồn dữ liệu và giới hạn

API VNDirect finfo v4. Các endpoint đang dùng:

| Endpoint | Dữ liệu |
|---|---|
| `stocks` | danh sách mã |
| `stock_prices` | giá ngày |
| `foreigns` | khối ngoại |
| `vnmarket_prices` | chỉ số |
| `ratios/latest` | chỉ số tài chính |
| `industry_classification` | ngành |
| `events` | sự kiện |
| `shareholders` | cổ đông |

Giới hạn của nguồn này:
- Giá ngày chỉ có từ 02/01/2013, khối ngoại từ 30/08/2018, chỉ số từ 24/08/2017.
- Không có tin tức.
- API có thể đổi hoặc chặn truy cập bất kỳ lúc nào. Nếu workflow báo lỗi ở bước tải dữ liệu, hãy kiểm tra lại API trước.

Thông tin chỉ để tham khảo, không phải khuyến nghị đầu tư.

## Bản tin mỗi phiên và kênh Telegram

`python3 brief.py` viết bản tin tiếng Việt từ `data/market.json` và `data/events.json` vào `data/brief/` (`latest.md`, `<ngày>.md`, `latest.html.txt` cho Telegram). Trên GitHub Pages bản tin nằm ở `/data/brief/latest.md`.

Để workflow tự gửi lên kênh Telegram sau mỗi phiên:

1. Tạo bot bằng @BotFather, lấy token.
2. Tạo kênh công khai, thêm bot làm quản trị viên có quyền đăng bài.
3. Vào Settings → Secrets and variables → Actions của repo, thêm `TELEGRAM_BOT_TOKEN` (token) và `TELEGRAM_CHAT_ID` (ví dụ `@ten_kenh`).

Không có hai secret này thì workflow chỉ ghi file, không gửi. Bản tin chỉ gửi khi dữ liệu là phiên của ngày hôm nay (ngày nghỉ không gửi lại phiên cũ). Kế hoạch kinh doanh: `docs/kinh-doanh/2026-12-17-ke-hoach-kiem-tien.md`.
