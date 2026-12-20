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
- `fact_prop_daily`: tự doanh mua, bán, ròng theo mã và phiên (VNDirect finfo, chỉ cổ phiếu).
- `dim_macro_series` và `fact_macro_obs`: mỗi chỉ tiêu có tần suất (D/W/M/Q/Y), kỳ dữ liệu, ngày công bố riêng. Khoá là (chỉ tiêu, kỳ, ngày công bố) nên số tháng không bị lặp thành số ngày, và bản sửa số cũ được giữ lại. View `v_macro_latest` lấy bản mới nhất.
- `fact_fin_raw`: BCTC quý nguyên mẫu của nguồn (mô hình, mã chỉ tiêu, tên, giá trị) để đối chiếu.
- `fact_fin_item` và `fact_fin_ratio`: BCTC chuẩn hoá theo mã và kỳ (Q/Y); chỉ số ghi rõ lấy từ nguồn hay tự tính. Bảng ghép mã chỉ tiêu nằm trong `flow/fin_map.py`.
- View dòng tiền: `v_flow_stock_daily`, `v_flow_sector_daily`, `v_flow_market_daily`. Có cả giá trị tuyệt đối và tỷ lệ so với thanh khoản toàn thị trường: tỷ trọng GT, NN ròng/GT, tỷ trọng giao dịch khối ngoại, A/D, KL mã tăng/KL mã giảm.

## BCTC (nhóm D)
- Nguồn: VNDirect finfo, BCTC quý từ 2022 cho 28 ngân hàng và 40 mã vốn hoá lớn nhất (đổi bằng `--fin-top`). Lượt chạy ngày 11/12 chuẩn hoá được 50 mã, kỳ mới nhất là quý 3/2026.
- Chỉ số tự tính: ROE, ROA, ROIC, Vay/VCSH, nợ vay ròng, FCF, biên gộp, EPS, BVPS, P/E, P/B, EV/EBITDA, tăng trưởng quý cùng kỳ. Ngân hàng có thêm NIM, CIR, cho vay/tiền gửi KH, tăng trưởng tín dụng và huy động. Dòng KQKD và lưu chuyển tiền lấy tổng 4 quý gần nhất.
- Đối chiếu: VCB tự tính ROE 17,5%, P/E 9,7, P/B 1,59; VNDirect công bố 17,6%, 9,75, 1,60.
- vnstock: workflow chỉ cài vnstock khi repo có secret `FHSC_API_KEY`. Bản 6 (bản duy nhất còn cài được) đọc BCTC qua nguồn FHSC, cần khoá từ tài khoản chứng khoán Finhay; các bản 5 dùng nguồn KBS đã bị tác giả rút.

## Đối chiếu ngày 14/12/2026
- TCB quý 3/2026, so với BCTC hợp nhất đã công bố (thuyết minh 9.1): nợ nhóm 2, 3, 4, 5 khớp đến triệu đồng (7.641; 3.235; 2.462; 5.351 tỷ). Bao phủ tự tính 107,1%, ngân hàng công bố 107,0%.

## Kết quả lượt chạy thật ngày 11/12/2026
- 1.516 mã, khoảng 50.000 dòng giá và khối ngoại (45 ngày), 165 dòng chỉ số, 21.033 chỉ số định giá, 0 bước lỗi.
- Lượt này chạy giữa phiên (khoảng 11h), nên số phiên 11/12 là số tạm. Chạy lại sau 15h để có phiên đủ.
- Report mẫu: `report/report-2026-12-11.html`. Kết quả QA: `output/qa.txt`.

## Giới hạn hiện tại
- Đợt chuyển cổ phiếu niêm yết HNX sang HOSE (phiên cuối HNX 23/12/2026, tạm ngừng 24-25/12, HOSE từ 28/12): bảng chỉ số ghi rõ phiên khi số liệu chậm, bỏ chỉ số đã ngừng tính hơn 10 ngày (HNX, HNX30), và có ghi chú gián đoạn thanh khoản HOSE trong 20 phiên sau mốc 28/12.
- Tự doanh: VNDirect công bố sau giờ đóng cửa, nên lượt chạy trong phiên chưa có số của phiên đó; nguồn đôi khi thiếu trọn một phiên. Tổng các mã khớp với dòng tổng VNINDEX + HNX + UPCOM của chính nguồn.
- CASA, nợ xấu, bao phủ nợ xấu: lấy nợ nhóm 1-5 và tiền gửi không kỳ hạn từ thuyết minh qua Vietcap IQ (endpoint nội bộ của công ty chứng khoán, không cam kết; mỗi lượt ghi `output/bank_notes_probe.txt`).
  - CASA = tiền gửi không kỳ hạn / tiền gửi KH (không gồm ký quỹ, vốn chuyên dùng, hay sản phẩm sinh lời tự động mà một số ngân hàng tự cộng vào CASA khi công bố).
  - Nợ xấu = nợ nhóm 3-5 / tổng dư nợ theo nhóm. Vietcap điền nhóm 1 bằng phần còn lại của tổng cho vay KH, nên với ngân hàng mà thuyết minh phân loại trên một tổng nhỏ hơn (TCB quý 3/2026: 813,7 so với 868,5 nghìn tỷ), tỷ lệ ở đây thấp hơn số ngân hàng công bố (1,27% so với 1,36%).
  - Bao phủ nợ xấu = dự phòng rủi ro cho vay KH (CĐKT VNDirect) / nợ nhóm 3-5.
- LDR theo quy định, CAR: chưa đưa vào.
- Công ty chứng khoán và bảo hiểm dùng mẫu BCTC khác, chưa chuẩn hoá. Số cổ phiếu dùng số hiện tại cho mọi kỳ.
- Vĩ mô Việt Nam: CPI, lạm phát cơ bản, IIP, GDP (Cục Thống kê), tỷ giá trung tâm và M2 (NHNN) tự đọc (`flow/src_vn_macro.py`);
  kết quả từng nguồn ở `output/vn_macro_probe.txt`. PMI, liên ngân hàng, TPCP vẫn nhập tay trong `inputs/vn_macro.csv`; tín dụng còn trống.
- Số tự động đã lấy được lưu ở `output/macro_cache.csv`, để lượt nào FRED không trả lời thì report vẫn có số gần nhất.
- DXY: dùng chỉ số USD rộng của Fed (FRED DTWEXBGS) thay thế vì FRED không có DXY.
- Tỷ lệ của VNDirect là số thập phân (0,176 = 17,6%); report đã nhân 100.
