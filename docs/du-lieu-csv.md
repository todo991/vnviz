# Dữ liệu lịch sử chứng khoán Việt Nam (VNViz)

Nguồn: API công khai VNDirect finfo. Các file đều là CSV nén gzip, mã hoá UTF-8, có dòng tiêu đề.

| File | Nội dung | Từ | Số dòng |
|---|---|---|---|
| vn_stock_prices_daily.csv.gz | Giá ngày mọi cổ phiếu HOSE/HNX/UPCoM (1.954 mã, gồm cả mã đã huỷ niêm yết) | 02/01/2013 | 4.737.239 |
| vn_foreign_trading_daily.csv.gz | Mua/bán của nhà đầu tư nước ngoài theo mã | 30/08/2018 | 3.296.472 |
| vn_indices_daily.csv.gz | VNINDEX, VN30, HNX, HNX30, UPCOM | 24/08/2017 | ~11.600 |

## Cột giá cổ phiếu
- `code`: mã cổ phiếu; `floor`: sàn (HOSE/HNX/UPCOM); `date`: ngày giao dịch
- `open, high, low, close, average`: giá gốc (chưa điều chỉnh), đơn vị nghìn đồng
- `adOpen, adHigh, adLow, adClose`: giá đã điều chỉnh theo cổ tức và phát hành (nên dùng khi tính hiệu suất)
- `basicPrice, ceilingPrice, floorPrice`: giá tham chiếu, giá trần, giá sàn
- `nmVolume, nmValue`: khối lượng (cổ phiếu) và giá trị (đồng) khớp lệnh
- `ptVolume, ptValue`: khối lượng và giá trị giao dịch thoả thuận
- `listed_now`: 1 nếu mã còn niêm yết, 0 nếu đã huỷ niêm yết

## Cột khối ngoại
- `buyVol, sellVol, netVol`: khối lượng mua, bán, ròng (cổ phiếu)
- `buyVal, sellVal, netVal`: giá trị mua, bán, ròng (đồng)
- `currentRoom, totalRoom`: room còn lại và tổng room (cổ phiếu)

## Cột chỉ số
- `open, high, low, close` (điểm), `change, pctChange`
- `accumulatedVol, accumulatedVal`: khối lượng và giá trị toàn thị trường
- `advances, declines, noChange`: số mã tăng, giảm, đứng giá

## Đọc nhanh bằng Python
```python
import pandas as pd
df = pd.read_csv("vn_stock_prices_daily.csv.gz", parse_dates=["date"])
fpt = df[df.code == "FPT"].set_index("date")["adClose"]
```

## Giới hạn
- Nguồn không có giá ngày trước năm 2013, khối ngoại trước 08/2018, chỉ số trước 08/2017.
- Đây là dữ liệu tham khảo, không phải lời khuyên đầu tư.

## Đợt chuyển cổ phiếu niêm yết từ HNX sang HOSE (12/2026)
- Theo VNX: phiên cuối trên HNX là 23/12/2026, tạm ngừng 24-25/12, giao dịch trên HOSE từ 28/12/2026. Cổ phiếu UPCoM không đổi.
- Từ 28/12 các mã này mang `floor` = HOSE. Cột `floor` của các phiên trước lấy theo nguồn, nên có thể vẫn là HNX hoặc đã bị nguồn đổi thành HOSE; muốn biết sàn tại từng ngày thì đừng dựa vào cột này cho giai đoạn trước 28/12.
- Phiên 24-25/12 các mã chuyển sàn không có dòng giá. Biên độ trên HOSE là ±7% (HNX trước đây ±10%).
- HNX và HNX30 ngừng tính từ 28/12/2026: chuỗi chỉ số dừng ở phiên cuối cùng.
- `listed_now` = 1 cho cả mã có giao dịch trong 7 ngày gần nhất mà nguồn tạm chưa xếp vào danh sách niêm yết.
