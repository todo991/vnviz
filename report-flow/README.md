# Report flow (bản thử)

Luồng thu thập dữ liệu cho report chứng khoán: giá và chỉ số (nhóm A), dòng tiền (nhóm B), vĩ mô (nhóm C), BCTC và chỉ số (nhóm D).
Lưu vào SQLite theo mã và ngày (`flow/schema.sql`), rồi dựng report HTML (`flow/report.py`).

```bash
python3 report-flow/flow/run.py all --days 45   # tải dữ liệu vào report-flow/data/market.db
python3 report-flow/flow/report.py              # tạo report-flow/report/report-YYYY-MM-DD.html
python3 -m unittest discover -s report-flow/tests
```

Số vĩ mô Việt Nam nhập ở `data/manual/vn_macro.csv` (mỗi dòng ghi kỳ, ngày công bố, nguồn).
Workflow `.github/workflows/report-flow.yml` chạy khi đẩy lên nhánh này hoặc chạy tay; kết quả là artifact riêng tư, không xuất bản.
