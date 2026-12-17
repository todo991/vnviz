# Kế hoạch kiếm tiền từ VNViz, dựa trên 25 dự đoán của a16z

Ngày lập: 17/12/2026. Mục tiêu: có đồng doanh thu đầu tiên trong 30 ngày, với vốn gần như bằng 0.

## 1. Kết luận ngắn

Đừng bắt đầu từ con số 0. Bạn đã có một tài sản mà hầu hết người đọc bài a16z không có: **VNViz**, công cụ xem toàn bộ cổ phiếu HOSE/HNX/UPCoM, tự cập nhật mỗi chiều, có lịch sử từ 2013, tín hiệu kỹ thuật, khối ngoại, sự kiện quyền.

Trong 25 dự đoán, có bốn dự đoán gắn thẳng vào tài sản này và ra tiền nhanh:

| Dự đoán a16z | Áp vào VNViz thành | Thời gian ra tiền |
|---|---|---|
| 23. Viết bằng giọng nói, đọc bằng tai | Bản tin thị trường do AI viết mỗi chiều, có bản đọc (audio) | 1–2 tuần |
| 17. Phi công Gundam | Nhà đầu tư cá nhân có "trợ lý" quét 1.600 mã thay họ: cảnh báo theo danh mục, bộ lọc gửi tận nơi | 2–4 tuần |
| 19. Mô hình hoá thế giới thực rẻ đi | Kiểm tra chiến lược trên dữ liệu 2013–nay trước khi dùng tiền thật (backtest) | 4–6 tuần |
| 1, 3, 9. AI là khách hàng | Dữ liệu chứng khoán Việt Nam dạng AI đọc được: `llms.txt`, JSON API, MCP server cho Claude/ChatGPT | 6–10 tuần |

Các dự đoán còn lại (điện toán sinh học, robot cũ, mật mã, di truyền, giao tiếp não–máy…) cần vốn, phòng lab hoặc đội ngũ lớn. Không phải chỗ cho người muốn có tiền sớm.

## 2. Mô hình kinh doanh: ba tầng

```
Tầng 1  MIỄN PHÍ, KÉO NGƯỜI      Bản tin AI mỗi chiều 15:45 → Telegram, Zalo OA, Facebook, TikTok
           │ (2–3% chuyển đổi)
Tầng 2  GÓI PRO 99k–199k/tháng   Cảnh báo theo danh mục, bộ lọc lưu sẵn gửi mỗi chiều,
           │                      backtest, tải CSV đầy đủ, nhóm Telegram riêng
Tầng 3  B2B / AI                 API + MCP server cho lập trình viên, fintech, KOL tài chính,
                                  công ty chứng khoán nhỏ (gói 1–10 triệu/tháng)
```

**Vì sao thứ tự này:** tầng 1 gần như đã có sẵn dữ liệu, chỉ cần viết thành bản tin và đẩy đi mỗi ngày. Người theo dõi là thứ duy nhất bạn chưa có, và mỗi ngày chậm là một ngày mất khán giả. Tầng 2 bán cho chính những người đó. Tầng 3 là chỗ "đi trước thời đại" theo đúng tinh thần a16z, nhưng chu kỳ bán B2B dài hơn, nên làm sau.

## 3. Con số dự kiến (giả định, cần kiểm chứng bằng thực tế)

| Mốc | Người theo dõi | Trả phí (2,5%) | Giá trung bình | Doanh thu/tháng |
|---|---|---|---|---|
| Tháng 1 | 1.000 | 25 | 149.000đ | ~3,7 triệu |
| Tháng 3 | 5.000 | 125 | 149.000đ | ~18,6 triệu |
| Tháng 6 | 15.000 | 375 | 149.000đ | ~56 triệu |
| + B2B | | 3–5 khách | 3 triệu | +9–15 triệu |

Chi phí vận hành: GitHub Actions và GitHub Pages miễn phí, Telegram miễn phí, phí AI viết bản tin vài trăm nghìn/tháng nếu dùng LLM. Gần như toàn bộ doanh thu là lãi gộp.

## 4. Lộ trình 30 ngày

### Tuần 1: Bản tin tự động (tầng 1). Đã bắt đầu.
- [x] `brief.py`: viết bản tin tiếng Việt từ dữ liệu phiên (chỉ số, độ rộng, ngành, top tăng/giảm, khối ngoại, tín hiệu, sự kiện sắp tới).
- [x] Gắn vào workflow 15:30: tự gửi lên kênh Telegram khi có token, đăng bản Markdown lên trang.
- [ ] **Bạn:** tạo bot Telegram qua @BotFather, tạo kênh công khai, thêm bot làm quản trị viên.
- [ ] **Bạn:** thêm hai secret vào GitHub repo (Settings → Secrets → Actions): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` (ví dụ `@ten_kenh`).
- [ ] **Bạn:** bật GitHub Pages (Settings → Pages → Source: GitHub Actions) nếu chưa bật.
- [ ] Đăng bản tin lên 3–5 nhóm Facebook chứng khoán, F319, Zalo mỗi ngày trong tuần đầu (thủ công, 10 phút/ngày).

### Tuần 2: Tăng người theo dõi
- [ ] Bản tin có ảnh: bản đồ nhiệt HOSE chụp tự động (Playwright đã có sẵn trong test).
- [ ] Bản audio 2–3 phút (dự đoán 23): đọc bản tin bằng giọng tiếng Việt (TTS), đăng Telegram và làm video ngắn TikTok/Reels/YouTube Shorts.
- [ ] Trang `ban-tin` trên web, mỗi phiên một trang riêng để Google tìm thấy (SEO "chứng khoán hôm nay").
- [ ] Mục tiêu cuối tuần: 300 người theo dõi.

### Tuần 3: Gói Pro và thanh toán (tầng 2)
- [ ] Thanh toán VietQR với xác nhận tự động qua PayOS hoặc SePay (webhook khi tiền về tài khoản). Không cần cổng thanh toán thẻ.
- [ ] Bot Telegram thu phí: người dùng gõ `/pro` → nhận mã QR → tiền về → bot tự thêm vào nhóm Pro và gia hạn 30 ngày.
- [ ] Tính năng Pro đầu tiên (rẻ nhất để làm, giá trị rõ nhất): **cảnh báo theo danh mục**. Người dùng gửi danh sách mã, mỗi chiều bot nhắn riêng mã nào có tín hiệu, khối ngoại mua/bán mạnh, sự kiện quyền sắp tới.
- [ ] Bán thử trước khi làm xong: mở 50 suất "thành viên sáng lập" 99.000đ/tháng, giữ giá trọn đời. Nếu không bán được 10 suất trong 7 ngày, đổi tính năng trước khi viết thêm code.

### Tuần 4: Backtest và chuẩn bị tầng 3
- [ ] Backtest đơn giản trên web: chọn tín hiệu (ví dụ "vượt đỉnh 20 phiên kèm khối lượng"), xem lợi nhuận trung bình sau 5/20/60 phiên từ 2013. Bản miễn phí xem 1 tín hiệu, Pro xem tất cả.
- [ ] `llms.txt` và các file JSON có mô tả, để Claude/ChatGPT đọc được dữ liệu VNViz (dự đoán 3, 9).
- [ ] Trang giới thiệu API cho lập trình viên, danh sách chờ.

### Tháng 2–3: Tầng 3
- [ ] MCP server "Chứng khoán Việt Nam" cho Claude, ChatGPT, Cursor: tra giá, lọc mã, khối ngoại, sự kiện. Thu phí theo gói hoặc theo lượt gọi.
- [ ] Chào bán cho KOL tài chính (họ cần số liệu làm nội dung mỗi ngày), công ty chứng khoán nhỏ, nhóm phân tích.

## 5. Rủi ro phải xử lý trước khi thu tiền

1. **Giấy phép tư vấn đầu tư.** Ở Việt Nam, tư vấn đầu tư chứng khoán là ngành nghề cần giấy phép của Uỷ ban Chứng khoán Nhà nước; cá nhân thu phí để "khuyến nghị mua/bán mã X" có thể bị xử phạt. Vì vậy VNViz chỉ bán **dữ liệu, thống kê và công cụ**. Không nói "nên mua", không hứa lợi nhuận, không làm nhóm "phím hàng". Mọi bản tin có dòng miễn trừ "Thông tin thống kê, không phải khuyến nghị đầu tư". Nên hỏi một luật sư trước khi mở gói Pro.
2. **Quyền sử dụng dữ liệu.** VNViz đang lấy dữ liệu từ API công khai của VNDirect. Dùng miễn phí và phi thương mại thì ít rủi ro; **thu tiền** (nhất là tầng 3 bán lại dữ liệu) thì cần xin phép VNDirect hoặc mua nguồn dữ liệu có giấy phép (ví dụ gói dữ liệu của SSI, FiinGroup, hoặc trực tiếp từ sở giao dịch) trước khi quy mô lớn. Tầng 2 bán *tính năng phân tích*, ít rủi ro hơn bán dữ liệu thô.
3. **Thuế và đăng ký kinh doanh.** Khi có doanh thu đều đặn, đăng ký hộ kinh doanh và kê khai thuế theo ngưỡng doanh thu hiện hành. Tài khoản nhận tiền nên là tài khoản riêng cho kinh doanh.

## 6. Những việc không làm

- Không bán tín hiệu mua/bán, không cam kết lợi nhuận.
- Không xây app di động ở giai đoạn này. Telegram và web là đủ.
- Không làm tầng 3 trước khi có người dùng thật ở tầng 1.
- Không viết thêm tính năng Pro nào trước khi có người trả tiền cho tính năng đầu tiên.

## 7. Thước đo mỗi tuần

| Chỉ số | Tuần 1 | Tuần 2 | Tuần 4 |
|---|---|---|---|
| Người theo dõi kênh | 50 | 300 | 1.000 |
| Bản tin gửi đúng giờ | 5/5 phiên | 5/5 | 5/5 |
| Người đăng ký Pro | — | — | 10–25 |
| Doanh thu | 0 | 0 | 1–3,7 triệu |

Nếu sau 4 tuần người theo dõi dưới 300, vấn đề nằm ở phân phối (kênh đăng, giờ đăng, nội dung), không phải ở sản phẩm. Sửa phân phối trước khi xây tiếp.
