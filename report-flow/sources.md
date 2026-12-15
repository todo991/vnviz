# Nguồn dữ liệu theo nhóm

Trạng thái "đã chạy" nghĩa là đã tải được trong lượt GitHub Actions ngày 11/12/2026 (tự doanh và thuyết minh ngân hàng: ngày 14/12/2026).

| Nhóm | Chỉ tiêu | Nguồn | Tần suất | Trạng thái |
|---|---|---|---|---|
| A | Danh sách mã, sàn, ngành ICB | VNDirect finfo (stocks, industry_classification) | ngày | đã chạy |
| A | OHLC, giá điều chỉnh, KL, GT, % | VNDirect finfo (stock_prices) | ngày | đã chạy |
| A | VNINDEX, VN30, HNX, HNX30, UPCOM, độ rộng | VNDirect finfo (vnmarket_prices) | ngày | đã chạy |
| A | Hiệu suất ngành | tính từ giá điều chỉnh và vốn hoá | ngày | đã chạy |
| B | Khối ngoại mua/bán/ròng theo mã | VNDirect finfo (foreigns) | ngày | đã chạy |
| B | Dòng tiền theo ngành, A/D, KL tăng/giảm, tỷ lệ so thanh khoản | tính trong view SQL | ngày | đã chạy |
| B | Tự doanh mua/bán/ròng theo mã (cổ phiếu 3 sàn) | VNDirect finfo (proprietary_trading) | ngày, sau giờ đóng cửa | đã chạy |
| C | Lợi suất UST 1/2/5/10Y | Bộ Tài chính Mỹ, bảng lợi suất par hằng ngày (XML, không cần khoá) | ngày, sau giờ đóng cửa Mỹ | đang chạy thử |
| C | Fed funds hiệu dụng (EFFR), biên trên mục tiêu | Fed New York, API công khai | ngày, sáng hôm sau giờ Mỹ | đang chạy thử |
| C | USD rộng, WTI, Brent | FRED (lượt nào FRED không trả lời thì dùng số lượt trước trong output/macro_cache.csv) | ngày | FRED không trả lời từ 14/12 |
| C | Đồng, chỉ số hàng hoá, CPI Mỹ | FRED | tháng | đã chạy |
| C | Vàng, USD/VND thị trường | currency-api qua jsDelivr | ngày | đã chạy |
| C | Tỷ giá trung tâm USD/VND | tự đọc trang tỷ giá của NHNN (sbv.gov.vn); file tay làm dự phòng | ngày, trước 9h | đang chạy thử |
| C | Lãi suất LNH, TPCP VN | nhập tay (NHNN, VIRA); cổng thống kê NHNN không trả lời máy chạy GitHub | ngày/tuần | nhập tay |
| C | CPI (so tháng trước, so cùng kỳ, bình quân), lạm phát cơ bản, IIP, GDP quý | tự đọc báo cáo kinh tế – xã hội của Cục Thống kê (nso.gov.vn); file tay làm dự phòng | tháng (đăng đầu tháng sau), GDP theo quý | đang chạy thử |
| C | PMI sản xuất | tự đọc thông cáo S&P Global; file tay làm dự phòng | tháng (ngày làm việc đầu tháng) | đang chạy thử |
| C | Tổng phương tiện thanh toán (M2): số dư và tăng so cuối năm trước | tự đọc trang thống kê NHNN (sbv.gov.vn) | tháng, trễ khoảng 2–3 tháng | đang chạy thử |
| C | Tăng trưởng tín dụng | NHNN; cổng thống kê không trả lời máy chạy GitHub, chưa có nguồn tự động | tháng | còn trống |
| D | P/E, P/B, P/S, ROE/ROA TTM, EPS, BVPS, vốn hoá, sở hữu NN | VNDirect finfo (ratios/latest) | ngày/quý | đã chạy |
| D | BCTC quý (CĐKT, KQKD, LCTT), doanh nghiệp và ngân hàng | VNDirect finfo (financial_statements, financial_models) | quý | đã chạy, 50 mã |
| D | NIM, CIR, ROE, ROIC, D/E, FCF, EV/EBITDA, tăng trưởng | tự tính từ BCTC | quý | đã chạy |
| D | Nợ theo nhóm 1-5, tiền gửi không kỳ hạn (thuyết minh BCTC) | Vietcap IQ (financial-statement?section=NOTE) | quý | đã chạy, 28 ngân hàng |
| D | CASA, nợ xấu, bao phủ nợ xấu | tự tính từ thuyết minh và CĐKT | quý | đã chạy |
| D | BCTC qua vnstock 6 | FHSC, cần khoá tài khoản Finhay | quý | chờ khoá |
