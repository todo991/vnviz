-- Khung lưu dữ liệu cho report chứng khoán (SQLite).
-- Nguyên tắc:
--   * Dữ liệu thị trường lưu theo (mã, ngày giao dịch), không chỉ giá mới nhất.
--   * Vĩ mô lưu theo (chuỗi, kỳ dữ liệu, ngày công bố): số tháng chỉ có một dòng mỗi kỳ,
--     không bị nhân lên thành dữ liệu ngày; lần sửa số (revision) thành dòng mới có release_date khác.
--   * BCTC lưu dạng dài (mã, kỳ, chỉ tiêu) để thêm chỉ tiêu không phải đổi bảng.
--   * Mọi dòng có source và ingested_at để truy ngược.

PRAGMA foreign_keys = ON;

-- ============ Danh mục ============
CREATE TABLE IF NOT EXISTS dim_security (
  ticker        TEXT PRIMARY KEY,
  exchange      TEXT,              -- HOSE / HNX / UPCOM
  name          TEXT,
  sector_l2     TEXT,              -- ngành ICB cấp 2 (theo nguồn)
  sector_l3     TEXT,              -- ngành ICB cấp 3
  is_bank       INTEGER DEFAULT 0, -- 1 nếu dùng bộ chỉ tiêu ngân hàng
  listed        INTEGER DEFAULT 1,
  source        TEXT,
  updated_at    TEXT
);

-- ============ Nhóm A: dữ liệu thị trường (ngày) ============
CREATE TABLE IF NOT EXISTS fact_price_daily (
  ticker      TEXT NOT NULL,
  trade_date  TEXT NOT NULL,       -- YYYY-MM-DD
  open REAL, high REAL, low REAL, close REAL,          -- giá gốc, nghìn đồng
  adj_open REAL, adj_high REAL, adj_low REAL, adj_close REAL,  -- giá điều chỉnh
  ref_price REAL, ceiling REAL, floor REAL,
  volume REAL,                     -- KL khớp lệnh (cp)
  value REAL,                      -- GT khớp lệnh (đồng)
  pt_volume REAL, pt_value REAL,   -- thoả thuận
  pct_change REAL,                 -- % so với tham chiếu (tính lại nếu nguồn thiếu)
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, trade_date)
);

CREATE TABLE IF NOT EXISTS fact_index_daily (
  index_code  TEXT NOT NULL,       -- VNINDEX, VN30, HNX, HNX30, UPCOM
  trade_date  TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL,
  pct_change REAL,
  volume REAL, value REAL,         -- toàn sàn/rổ, đồng
  advances INTEGER, declines INTEGER, unchanged INTEGER,
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (index_code, trade_date)
);

-- ============ Nhóm B: dòng tiền (ngày) ============
CREATE TABLE IF NOT EXISTS fact_foreign_daily (
  ticker      TEXT NOT NULL,
  trade_date  TEXT NOT NULL,
  buy_vol REAL, sell_vol REAL, net_vol REAL,
  buy_val REAL, sell_val REAL, net_val REAL,   -- đồng
  current_room REAL, total_room REAL,
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, trade_date)
);

-- Tự doanh: chưa có nguồn miễn phí ổn định; bảng để sẵn, nạp từ file khi có.
CREATE TABLE IF NOT EXISTS fact_prop_daily (
  ticker      TEXT NOT NULL,
  trade_date  TEXT NOT NULL,
  buy_val REAL, sell_val REAL, net_val REAL,
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, trade_date)
);

-- Dòng tiền theo mã: giá trị tuyệt đối và tỷ lệ so với thanh khoản toàn thị trường.
CREATE VIEW IF NOT EXISTS v_flow_stock_daily AS
WITH mkt AS (
  SELECT trade_date, SUM(value) AS mkt_value
  FROM fact_price_daily GROUP BY trade_date
)
SELECT p.ticker, p.trade_date, s.exchange, s.sector_l2,
       p.close, p.adj_close, p.pct_change, p.volume, p.value,
       m.mkt_value,
       p.value / NULLIF(m.mkt_value, 0)              AS value_share,     -- tỷ trọng thanh khoản
       f.buy_val, f.sell_val, f.net_val              AS foreign_net,
       f.net_val / NULLIF(p.value, 0)                AS foreign_net_to_value,
       f.net_val / NULLIF(m.mkt_value, 0)            AS foreign_net_to_mkt,
       pr.net_val                                    AS prop_net,
       pr.net_val / NULLIF(m.mkt_value, 0)           AS prop_net_to_mkt,
       CASE WHEN p.pct_change > 0 THEN p.volume ELSE 0 END AS up_volume,
       CASE WHEN p.pct_change < 0 THEN p.volume ELSE 0 END AS down_volume,
       CASE WHEN p.pct_change > 0 THEN p.value  ELSE 0 END AS up_value,
       CASE WHEN p.pct_change < 0 THEN p.value  ELSE 0 END AS down_value
FROM fact_price_daily p
JOIN mkt m USING (trade_date)
LEFT JOIN dim_security s ON s.ticker = p.ticker
LEFT JOIN fact_foreign_daily f ON f.ticker = p.ticker AND f.trade_date = p.trade_date
LEFT JOIN fact_prop_daily pr ON pr.ticker = p.ticker AND pr.trade_date = p.trade_date;

-- Dòng tiền theo ngành.
CREATE VIEW IF NOT EXISTS v_flow_sector_daily AS
SELECT trade_date, COALESCE(sector_l2, 'Chưa phân ngành') AS sector_l2,
       COUNT(*)                                   AS n_stocks,
       SUM(value)                                 AS value,
       SUM(value) / MAX(mkt_value)                AS value_share,
       SUM(COALESCE(foreign_net, 0))              AS foreign_net,
       SUM(COALESCE(foreign_net, 0)) / MAX(mkt_value) AS foreign_net_to_mkt,
       SUM(up_value) - SUM(down_value)            AS net_up_value,   -- GT mã tăng trừ GT mã giảm
       SUM(CASE WHEN pct_change > 0 THEN 1 ELSE 0 END) AS advances,
       SUM(CASE WHEN pct_change < 0 THEN 1 ELSE 0 END) AS declines,
       SUM(pct_change * value) / NULLIF(SUM(value), 0) AS pct_change_value_wtd
FROM v_flow_stock_daily
GROUP BY trade_date, COALESCE(sector_l2, 'Chưa phân ngành');

-- Dòng tiền toàn thị trường.
CREATE VIEW IF NOT EXISTS v_flow_market_daily AS
SELECT trade_date,
       SUM(value)                              AS mkt_value,
       SUM(COALESCE(foreign_net, 0))           AS foreign_net,
       SUM(COALESCE(buy_val, 0))               AS foreign_buy,
       SUM(COALESCE(sell_val, 0))              AS foreign_sell,
       SUM(COALESCE(foreign_net, 0)) / NULLIF(SUM(value), 0) AS foreign_net_to_mkt,
       (SUM(COALESCE(buy_val,0)) + SUM(COALESCE(sell_val,0))) / NULLIF(2*SUM(value), 0) AS foreign_participation,
       SUM(COALESCE(prop_net, 0))              AS prop_net,
       SUM(CASE WHEN pct_change > 0 THEN 1 ELSE 0 END) AS advances,
       SUM(CASE WHEN pct_change < 0 THEN 1 ELSE 0 END) AS declines,
       CAST(SUM(CASE WHEN pct_change > 0 THEN 1 ELSE 0 END) AS REAL)
         / NULLIF(SUM(CASE WHEN pct_change < 0 THEN 1 ELSE 0 END), 0) AS ad_ratio,
       SUM(up_volume)   AS up_volume,
       SUM(down_volume) AS down_volume,
       SUM(up_volume) / NULLIF(SUM(down_volume), 0) AS up_down_volume_ratio
FROM v_flow_stock_daily
GROUP BY trade_date;

-- ============ Nhóm C: vĩ mô ============
CREATE TABLE IF NOT EXISTS dim_macro_series (
  series_id    TEXT PRIMARY KEY,   -- mã nội bộ, vd VN_CPI_YOY, US_UST10Y
  name         TEXT NOT NULL,
  country      TEXT,               -- VN / US / GLOBAL
  unit         TEXT,               -- %, VND/USD, điểm, USD/thùng…
  frequency    TEXT NOT NULL CHECK (frequency IN ('D','W','M','Q','Y')),
  value_kind   TEXT,               -- level / yoy / mom / ytd / rate
  source       TEXT,
  source_code  TEXT,               -- mã ở nguồn, vd DGS10
  notes        TEXT
);

CREATE TABLE IF NOT EXISTS fact_macro_obs (
  series_id    TEXT NOT NULL REFERENCES dim_macro_series(series_id),
  period_date  TEXT NOT NULL,      -- ngày cuối kỳ (tháng 11/2026 -> 2026-11-30; ngày -> chính ngày đó)
  period_label TEXT,               -- '2026-11', '2026Q3', '2026-12-10'
  value        REAL,
  release_date TEXT NOT NULL,      -- ngày công bố/ngày lấy được số; khác period_date với số tháng/quý
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (series_id, period_date, release_date)
);

-- Bản mới nhất của mỗi kỳ (bỏ các bản đã bị sửa).
CREATE VIEW IF NOT EXISTS v_macro_latest AS
SELECT o.*, d.name, d.country, d.unit, d.frequency, d.value_kind
FROM fact_macro_obs o
JOIN dim_macro_series d USING (series_id)
WHERE o.release_date = (SELECT MAX(release_date) FROM fact_macro_obs x
                        WHERE x.series_id = o.series_id AND x.period_date = o.period_date);

-- ============ Nhóm D: báo cáo tài chính ============
CREATE TABLE IF NOT EXISTS fact_fin_item (
  ticker       TEXT NOT NULL,
  period_type  TEXT NOT NULL CHECK (period_type IN ('Q','Y')),
  fiscal_year  INTEGER NOT NULL,
  fiscal_q     INTEGER NOT NULL DEFAULT 0,  -- 0 cho năm
  period_end   TEXT,
  statement    TEXT,               -- BS / IS / CF / NOTE
  item         TEXT NOT NULL,      -- mã chuẩn hoá, xem fin_items.csv
  value        REAL,               -- đồng
  release_date TEXT,
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, period_type, fiscal_year, fiscal_q, item)
);

-- Chỉ số do nguồn tính sẵn (P/E, P/B…) và chỉ số do luồng tự tính (ROE, NIM…).
CREATE TABLE IF NOT EXISTS fact_fin_ratio (
  ticker       TEXT NOT NULL,
  as_of        TEXT NOT NULL,      -- ngày tính (định giá) hoặc ngày cuối kỳ (chỉ số BCTC)
  period_type  TEXT,               -- Q / Y / TTM / LATEST
  ratio        TEXT NOT NULL,
  value        REAL,
  method       TEXT,               -- 'source' hoặc 'computed'
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, as_of, ratio, method)
);

-- ============ Nhật ký chạy ============
CREATE TABLE IF NOT EXISTS etl_run (
  run_id      TEXT,
  job         TEXT,
  started_at  TEXT,
  finished_at TEXT,
  rows        INTEGER,
  status      TEXT,
  message     TEXT
);

-- BCTC dạng thô từ vnstock: giữ nguyên tên chỉ tiêu của nguồn để đối chiếu, rồi mới chuẩn hoá sang fact_fin_item.
CREATE TABLE IF NOT EXISTS fact_fin_raw (
  ticker      TEXT NOT NULL,
  statement   TEXT NOT NULL,       -- BS / IS / CF / RATIO
  period      TEXT NOT NULL,       -- '2025' hoặc '2025-Q4'
  item_key    TEXT NOT NULL,       -- id/line_code của nguồn, hoặc tên cột
  item_name   TEXT,
  level       INTEGER,
  value       REAL,
  source TEXT, ingested_at TEXT,
  PRIMARY KEY (ticker, statement, period, item_key)
);
