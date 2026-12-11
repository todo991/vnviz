"""Kết nối SQLite và hàm ghi (upsert) dùng chung. Chỉ dùng thư viện chuẩn."""
import datetime as dt
import os
import sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB = os.path.join(HERE, "..", "data", "market.db")


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path=None):
    path = os.path.abspath(path or os.environ.get("REPORT_DB") or DEFAULT_DB)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    with open(os.path.join(HERE, "schema.sql"), encoding="utf-8") as f:
        con.executescript(f.read())
    return con


def upsert(con, table, rows, source=None):
    """Ghi đè theo khoá chính. rows: danh sách dict cùng bộ khoá."""
    rows = list(rows)
    if not rows:
        return 0
    stamp = now()
    cols = list(rows[0].keys())
    table_cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
    for extra, val in (("source", source), ("ingested_at", stamp)):
        if extra in table_cols and extra not in cols:
            cols.append(extra)
            for r in rows:
                r[extra] = val
    bad = [c for c in cols if c not in table_cols]
    if bad:
        raise ValueError(f"{table}: cột không có trong bảng {bad}")
    sql = f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})"
    con.executemany(sql, ([r.get(c) for c in cols] for r in rows))
    con.commit()
    return len(rows)


def log_run(con, run_id, job, started, rows, status, message=""):
    con.execute("INSERT INTO etl_run VALUES (?,?,?,?,?,?,?)",
                (run_id, job, started, now(), rows, status, message[:500]))
    con.commit()
