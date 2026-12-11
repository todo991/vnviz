# Luồng thu thập dữ liệu cho report chứng khoán (bản chạy được đầu tiên)

Mã nguồn đặt trên nhánh `report-flow` của repo riêng todo991/vnviz, thư mục `report-flow/`. Nhánh main không bị đụng tới. Thư mục này là bản sao để xem nhanh.

## Chạy thế nào
- Trên GitHub: tab Actions > "report-flow" > Run workflow (chọn số ngày, mặc định 45). Workflow chạy kiểm thử, tải 4 nhóm dữ liệu vào SQLite, dựng report HTML, chạy QA, rồi ghi `output/report-<ngày>.html` và `output/qa.txt` lên nhánh report-flow.
- Trên máy có mạng: `cd report-flow/flow && python3 run.py all --days 45 && python3 report.py && python3 qa.py`. Chỉ cần Python 3, không cần thư viện ngoài.
- Kiểm thử offline: `python3 -m unittest discover -s tests` (7 kiểm thử).

## Cấu trúc lưu (flow/schema.sql)
- Khoá chung: mã (ticker) và ngày.
- `dim_security`: mã, sàn, tên, ngành ICB cấp 2/3, cờ ngân hàng.
- `fact_price_daily`: OHLC gốc và điều chỉnh, KL, GT khớp và thoả thuận, % thay đổi.
- `fact_index_daily`: VNINDEX, VN30, HNX, HNX30, UPCOM, kèm số mã tăng/giảm/đứng.
- `fact_foreign_daily`: KL và GT mua, bán, ròng của khối ngoại, room còn lại.
- `fact_prop_daily`: tự doanh, để trống vì chưa có nguồn miễn phí.
- `dim_macro_series` và `fact_macro_obs`: mỗi chỉ tiêu có tần suất (D/W/M/Q/Y), kỳ dữ liệu, ngày công bố riêng. Khoá là (chỉ tiêu, kỳ, ngày công bố) nên số tháng không bị lặp thành số ngày, và bản sửa số cũ được giữ lại. View `v_macro_latest` lấy bản mới nhất.
- `fact_fin_raw`: BCTC quý nguyên mẫu của nguồn (mô hình, mã chỉ tiêu, tên, giá trị) để đối chiếu.
- `fact_fin_item` và `fact_fin_ratio`: BCTC chuẩn hoá theo mã và kỳ (Q/Y); chỉ số ghi rõ lấy từ nguồn hay tự tính. Bảng ghép mã chỉ tiêu nằm trong `flow/fin_map.py`.
- View dòng tiền: `v_flow_stock_daily`, `v_flow_sector_daily`, `v_flow_market_daily`. Có cả giá trị tuyệt đối và tỷ lệ so với thanh khoản toàn thị trường: tỷ trọng GT, NN ròng/GT, tỷ trọng giao dịch khối ngoại, A/D, KL mã tăng/KL mã giảm.

## BCTC (nhóm D)
- Nguồn: VNDirect finfo, BCTC quý từ 2022 cho 28 ngân hàng và 40 mã vốn hoá lớn nhất (đổi bằng `--fin-top`). Lượt chạy ngày 11/12 chuẩn hoá được 50 mã, kỳ mới nhất là quý 3/2026.
- Chỉ số tự tính: ROE, ROA, ROIC, Vay/VCSH, nợ vay ròng, FCF, biên gộp, EPS, BVPS, P/E, P/B, EV/EBITDA, tăng trưởng quý cùng kỳ. Ngân hàng có thêm NIM, CIR, cho vay/tiền gửi KH, tăng trưởng tín dụng và huy động. Dòng KQKD và lưu chuyển tiền lấy tổng 4 quý gần nhất.
- Đối chiếu: VCB tự tính ROE 17,5%, P/E 9,7, P/B 1,59; VNDirect công bố 17,6%, 9,75, 1,60.
- vnstock: workflow chỉ cài vnstock khi repo có secret `FHSC_API_KEY`. Bản 6 (bản duy nhất còn cài được) đọc BCTC qua nguồn FHSC, cần khoá từ tài khoản chứng khoán Finhay; các bản 5 dùng nguồn KBS đã bị tác giả rút.

## Kết quả lượt chạy thật ngày 11/12/2026
- 1.516 mã, khoảng 50.000 dòng giá và khối ngoại (45 ngày), 165 dòng chỉ số, 21.033 chỉ số định giá, 0 bước lỗi.
- Lượt này chạy giữa phiên (khoảng 11h), nên số phiên 11/12 là số tạm. Chạy lại sau 15h để có phiên đủ.
- Report mẫu: `report/report-2026-12-11.html`. Kết quả QA: `output/qa.txt`.

## Giới hạn hiện tại
- Tự doanh: chưa có nguồn miễn phí ổn định, cột để trống.
- CASA, nợ xấu, bao phủ nợ xấu và LDR theo quy định nằm trong thuyết minh BCTC, nguồn hiện tại chưa có.
- Công ty chứng khoán và bảo hiểm dùng mẫu BCTC khác, chưa chuẩn hoá. Số cổ phiếu dùng số hiện tại cho mọi kỳ.
- Vĩ mô Việt Nam: nhập tay trong `inputs/vn_macro.csv`, mỗi dòng ghi nguồn. Tín dụng, M2, GDP, IIP còn trống.
- DXY: dùng chỉ số USD rộng của Fed (FRED DTWEXBGS) thay thế vì FRED không có DXY.
- Tỷ lệ của VNDirect là số thập phân (0,176 = 17,6%); report đã nhân 100.
