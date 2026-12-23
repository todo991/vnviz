# VNViz: công cụ xem thị trường chứng khoán Việt Nam

VNViz là website tĩnh, lấy cảm hứng từ Finviz, cho cổ phiếu HOSE, HNX và UPCoM. Dữ liệu lấy từ API công khai của VNDirect (`api-finfo.vndirect.com.vn`).

## Tính năng

| Trang | Đường dẫn | Nội dung |
|---|---|---|
| Tổng quan | `#tong-quan` | Chỉ số, bản đồ HOSE, độ rộng, nhóm ngành, tin mới, khối ngoại và tự doanh, hàng hoá và tỷ giá, tín hiệu, các bảng tăng/giảm |
| Bộ lọc | `#bo-loc` | Hơn 50 tiêu chí với mức có sẵn hoặc khoảng tự nhập, 11 bộ lọc mẫu, lưu bộ lọc, link chia sẻ, cột tuỳ chọn, lưới biểu đồ, CSV |
| Bản đồ | `#ban-do` | Bản đồ nhiệt 13 thước đo, phóng to từng ngành, biểu đồ bong bóng |
| Ngành | `#nganh` | Thống kê theo nhóm ngành cấp 2 và cấp 3 |
| Dòng tiền | `#dong-tien` | Khối ngoại và tự doanh theo phiên, luỹ kế, theo mã, theo ngành; độ rộng; khớp lệnh và thoả thuận |
| Tin tức | `#tin-tuc`, `#noi-bo` | Tin và công bố thông tin 14 ngày; giao dịch nội bộ và cổ đông lớn 120 ngày |
| Lịch | `#lich` | Cổ tức, phát hành, đại hội cổ đông… nhóm theo ngày |
| Theo dõi | `#theo-doi` | Danh sách theo dõi và so sánh tối đa 6 mã (lưu trong trình duyệt) |
| Danh mục | `#danh-muc` | Lãi lỗ, tỷ trọng ngành, so với VN-Index, nhập từ bảng tính (lưu trong trình duyệt) |
| Chi tiết mã | `#ma-FPT` | Biểu đồ nến từ ngày niêm yết, sớm nhất 28/07/2000 (kéo, phóng to, toàn màn hình, lưu ảnh, 9 lớp chỉ báo), báo cáo tài chính quý/năm, định giá so với 5 năm, giá mục tiêu, dòng tiền, tin tức, cổ tức, cổ đông, hồ sơ, cùng ngành |
| Chỉ số | `#chi-so-VNINDEX` | Biểu đồ (VN-Index từ 28/07/2000, HNX-Index từ 02/11/2005, chỉ số khác từ 2017), hiệu suất, mã kéo lên/kéo xuống (ước tính) |

Quy ước hiển thị: màu bảng điện Việt Nam (tím trần, xanh tăng, vàng tham chiếu, đỏ giảm, xanh lam sàn). Giá tính bằng nghìn đồng, vốn hoá bằng tỷ đồng. Biểu đồ dùng giá đã điều chỉnh.

## Cấu trúc thư mục

```
index.html, app.css           khung trang và kiểu dáng (JavaScript thuần, vẽ bằng canvas, không cần build)
core.js                       phần dùng chung: định dạng số, tải dữ liệu, bản đồ nhiệt, chú giải thuật ngữ
chart.js                      biểu đồ cột/đường và biểu đồ giá
screener.js, quote.js         bộ lọc; trang mã và trang chỉ số
pages.js                      các trang còn lại
app.js                        tìm kiếm, nền sáng tối, điều hướng (nạp sau cùng)
lib.js                        hàm tính toán dùng chung: SMA, EMA, RSI, MACD, Bollinger, gộp tuần/tháng, giải mã lịch sử
fetch.py                      tải dữ liệu thị trường hiện tại, 400 phiên gần nhất, sự kiện, cổ đông
fetch_more.py                 báo cáo tài chính, hồ sơ, tin tức, giá mục tiêu, tự doanh, hàng hoá (chạy sau fetch.py)
fund.py                       công thức cho fetch_more.py: tăng trưởng, EV/EBITDA, Piotroski, giá mục tiêu, giao dịch nội bộ
fetch_full.py                 tải lịch sử dài nhất, nối phần 2000-2012, giữ giá điều chỉnh đúng khi có cổ tức/chia tách mới, và xuất CSV
make_pre2013.py               tạo static/ từ bộ dữ liệu CafeF (đã chạy, không cần chạy lại)
static/                       giá 2000-2012 của 653 mã và VN-Index, HNX-Index trước 08/2017 (không đổi nên lưu trong repo)
signals.py                    tín hiệu kỹ thuật, khối ngoại, chuẩn hoá sự kiện và cổ đông
history.py                    định dạng lưu lịch sử theo cột, số nguyên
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
python3 fetch_more.py     # khoảng 1 phút (lần đầu lâu hơn): data/fin/, data/info/, data/tin/, data/news.json, data/flow.json…
python3 fetch_full.py     # lần đầu khoảng 20-25 phút, các lần sau vài phút: data/full/ và export/*.csv.gz
python3 -m http.server 8000
# mở http://localhost:8000
```

- `python3 fetch.py extras` chỉ tải lại sự kiện và cổ đông.
- `fetch_full.py` lưu đệm mỗi tháng thành một file trong `data/raw/`. Lần chạy sau chỉ tải lại tháng hiện tại; nếu bị ngắt giữa chừng thì chạy lại sẽ tiếp tục.
- Nếu chưa có `data/full/`, trang vẫn chạy và biểu đồ dùng lịch sử 400 phiên.

### Dashboard một file để chia sẻ

```bash
python3 build_single.py   # tạo dist/vnviz-dashboard.html (khoảng 37 MB)
```

File này chứa sẵn giao diện và dữ liệu nén, mở thẳng bằng trình duyệt, không cần máy chủ. File có đủ lịch sử giá (từ 2000 nếu có) của mọi mã đang niêm yết, chỉ giải nén khi mở mã đó.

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

1. Chạy kiểm thử Python, sau đó chạy `fetch.py`, `fetch_more.py` và `fetch_full.py`. Dữ liệu thô được lưu đệm bằng `actions/cache`, nên chỉ lần đầu là tải toàn bộ.
2. Tạo dashboard một file.
3. Xuất bản trang lên GitHub Pages. Trang gồm cả lịch sử đầy đủ, dashboard tải được ở `/vnviz-dashboard.html`.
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
- Giá từ 02/01/2013, khối ngoại từ 30/08/2018 và chỉ số từ 24/08/2017 lấy từ VNDirect. Giá 2000-2012 và chỉ số trước 08/2017 lấy từ CafeF: chỉ nối mã có giá gốc hai nguồn khớp nhau ở đầu năm 2013 (548 mã đang niêm yết).
- 104 mã niêm yết trước 2013 vẫn chỉ có giá từ 02/01/2013 (ACB, SHB, VND, VIX, VCG…), phần lớn là mã đã chuyển sàn: bộ dữ liệu CafeF không giữ phần trước đó.
- Ở 8 mã (DGT, GIL, GMD, HAP, RAL, REE, SAM, TMS) nguồn bỏ sót hoặc đặt sai ngày điều chỉnh giá trong giai đoạn 2001-2010; `make_pre2013.py` sửa bằng suy luận từ biên độ giá.
- Không có tin tức.
- API có thể đổi hoặc chặn truy cập bất kỳ lúc nào. Nếu workflow báo lỗi ở bước tải dữ liệu, hãy kiểm tra lại API trước.
- Đợt chuyển cổ phiếu niêm yết HNX sang HOSE (phiên cuối HNX 23/12/2026, tạm ngừng 24-25/12, HOSE từ 28/12): thẻ chỉ số ghi rõ phiên khi số liệu chậm hơn phiên mới nhất, và ẩn hẳn khi chậm hơn 10 ngày (HNX-Index sau khi ngừng tính); bản đồ ẩn nút sàn không còn mã; mã vừa giao dịch mà nguồn tạm bỏ khỏi danh sách niêm yết vẫn được giữ lại. Xem thêm `docs/du-lieu-csv.md`.

Thông tin chỉ để tham khảo, không phải khuyến nghị đầu tư.
