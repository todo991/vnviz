#!/usr/bin/env python3
"""Bản tin thị trường mỗi phiên, viết từ data/market.json và data/events.json.

Chạy:  python3 brief.py           ghi data/brief/latest.md, data/brief/<ngày>.md, data/brief/latest.html.txt
       python3 brief.py --send    ghi file rồi gửi lên Telegram nếu có TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID
Biến môi trường SITE_URL: đường dẫn trang VNViz để gắn link mã (mặc định GitHub Pages của repo).
Chỉ dùng thư viện chuẩn. Phần tính toán là hàm thuần, có test trong tests/test_brief.py.
"""
import datetime as dt, html, json, os, sys, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("SITE_URL") or "https://todo991.github.io/vnviz/"
MIN_CAP = 1000      # tỷ đồng: bỏ mã quá nhỏ khỏi các bảng xếp hạng
MIN_VAL = 5e9       # đồng: giá trị khớp tối thiểu trong phiên
INDEX_NAMES = {"VNINDEX": "VN-Index", "VN30": "VN30", "HNX": "HNX-Index", "UPCOM": "UPCoM"}
DISCLAIMER = "Thông tin thống kê tự động từ dữ liệu công khai, không phải khuyến nghị đầu tư."


# ---------- định dạng số kiểu Việt Nam ----------
def vn(x, d=0):
    s = f"{x:,.{d}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def pct(x):
    return ("+" if x > 0 else "") + vn(x, 2) + "%"


def bil(x):
    """Đồng → 'x,y tỷ'."""
    return vn(x / 1e9, 1) + " tỷ"


def esc(s):
    return html.escape(str(s), quote=False)


# ---------- tính toán ----------
def _fresh(stocks, as_of):
    return [s for s in stocks if s.get("last") == as_of and s.get("pct") is not None]


def _big(s):
    return (s.get("mc") or 0) >= MIN_CAP and (s.get("val") or 0) >= MIN_VAL


def breadth(stocks, as_of):
    b = {"up": 0, "down": 0, "flat": 0, "ceil": 0, "floor": 0}
    for s in _fresh(stocks, as_of):
        if s.get("vol") == 0:  # không có giao dịch: không tính vào độ rộng
            continue
        p = s["pct"]
        b["up" if p > 0 else "down" if p < 0 else "flat"] += 1
        if s.get("ce") and s.get("p") and s["p"] >= s["ce"]:
            b["ceil"] += 1
        elif s.get("fl") and s.get("p") and s["p"] <= s["fl"]:
            b["floor"] += 1
    return b


def sector_moves(stocks, as_of):
    """[(ngành, % thay đổi bình quân theo vốn hoá)], giảm dần."""
    acc = {}
    for s in _fresh(stocks, as_of):
        mc = s.get("mc") or 0
        if mc <= 0:
            continue
        w, t = acc.get(s.get("sec") or "Khác", (0.0, 0.0))
        acc[s.get("sec") or "Khác"] = (w + mc, t + mc * s["pct"])
    out = [(k, t / w) for k, (w, t) in acc.items() if w]
    return sorted(out, key=lambda x: -x[1])


def movers(stocks, as_of, n=5):
    big = [s for s in _fresh(stocks, as_of) if _big(s)]
    up = sorted((s for s in big if s["pct"] > 0), key=lambda s: -s["pct"])[:n]
    down = sorted((s for s in big if s["pct"] < 0), key=lambda s: s["pct"])[:n]
    return up, down


def foreign(stocks, as_of, n=5):
    rows = [s for s in stocks if s.get("last") == as_of and s.get("fnet")]
    return {"total": sum(s["fnet"] for s in rows),
            "buy": sorted((s for s in rows if s["fnet"] > 0), key=lambda s: -s["fnet"])[:n],
            "sell": sorted((s for s in rows if s["fnet"] < 0), key=lambda s: s["fnet"])[:n]}


def notable_signals(stocks, as_of, keys=("newhigh", "breakout20", "golden", "newlow", "breakdown20"), n=6):
    """{tín hiệu: [mã lớn, thanh khoản tốt nhất trước]} cho các tín hiệu đáng chú ý."""
    out = {}
    for k in keys:
        rows = [s for s in _fresh(stocks, as_of) if _big(s) and k in (s.get("sig") or [])]
        rows.sort(key=lambda s: -(s.get("val") or 0))
        if rows:
            out[k] = [s["c"] for s in rows[:n]]
    return out


def upcoming(events, stocks, as_of, days=7, n=8):
    big = {s["c"] for s in stocks if (s.get("mc") or 0) >= MIN_CAP}
    end = (dt.date.fromisoformat(as_of) + dt.timedelta(days=days)).isoformat()
    ev = [e for e in events if as_of < e.get("d", "") <= end and e.get("c") in big]
    return sorted(ev, key=lambda e: (e["d"], e["c"]))[:n]


def _dmy(iso):
    y, m, d = iso[:10].split("-")
    return f"{d}/{m}/{y}"


# ---------- dựng bản tin ----------
def build(market, events, site=SITE):
    as_of = market["asOf"]
    st = market["stocks"]
    sig_names = market.get("signals", {})
    b = breadth(st, as_of)
    sec = sector_moves(st, as_of)
    up, down = movers(st, as_of)
    fr = foreign(st, as_of)
    sg = notable_signals(st, as_of)
    ev = upcoming(events, st, as_of)
    link = lambda c: f"{site}#ma-{c}"  # noqa: E731

    # mỗi phần là danh sách (markdown, telegram-html)
    lines = []
    def add(md, tg=None):
        lines.append((md, md if tg is None else tg))

    add(f"# Bản tin VNViz phiên {_dmy(as_of)}", f"<b>📊 Bản tin VNViz phiên {_dmy(as_of)}</b>")
    add("")
    for code, name in INDEX_NAMES.items():
        i = market.get("indices", {}).get(code)
        if not i or i.get("close") is None:
            continue
        t = f"{name}: {vn(i['close'], 2)} ({pct(i.get('pct') or 0)})"
        add(f"- **{t}**", f"• <b>{esc(t)}</b>")
    vni = market.get("indices", {}).get("VNINDEX", {})
    if vni.get("val"):
        add(f"- Giá trị khớp HOSE: {bil(vni['val'])}", f"• Giá trị khớp HOSE: {bil(vni['val'])}")
    add("")
    t = (f"Độ rộng (mã có giao dịch): {b['up']} tăng ({b['ceil']} trần), "
         f"{b['down']} giảm ({b['floor']} sàn), {b['flat']} đứng giá.")
    add(t, esc(t))

    if sec:
        add("")
        add("## Ngành", "\n<b>Ngành</b>")
        best = ", ".join(f"{n} {pct(v)}" for n, v in sec[:3])
        worst = ", ".join(f"{n} {pct(v)}" for n, v in sec[::-1][:3] if v < 0)
        add(f"- Mạnh nhất: {best}", f"🟢 {esc(best)}")
        if worst:
            add(f"- Yếu nhất: {worst}", f"🔴 {esc(worst)}")

    def codes(rows, val):
        md = ", ".join(f"[{s['c']}]({link(s['c'])}) {val(s)}" for s in rows)
        tg = ", ".join(f'<a href="{esc(link(s["c"]))}">{esc(s["c"])}</a> {esc(val(s))}' for s in rows)
        return md, tg

    if up or down:
        add("")
        add("## Cổ phiếu vốn hoá lớn biến động mạnh", "\n<b>Vốn hoá lớn biến động mạnh</b>")
        if up:
            md, tg = codes(up, lambda s: pct(s["pct"]))
            add(f"- Tăng: {md}", f"🟢 {tg}")
        if down:
            md, tg = codes(down, lambda s: pct(s["pct"]))
            add(f"- Giảm: {md}", f"🔴 {tg}")

    if fr["buy"] or fr["sell"]:
        add("")
        word = "mua ròng" if fr["total"] >= 0 else "bán ròng"
        add(f"## Khối ngoại {word} {bil(abs(fr['total']))}", f"\n<b>Khối ngoại {word} {bil(abs(fr['total']))}</b>")
        if fr["buy"]:
            md, tg = codes(fr["buy"], lambda s: bil(s["fnet"]))
            add(f"- Mua ròng: {md}", f"🟢 {tg}")
        if fr["sell"]:
            md, tg = codes(fr["sell"], lambda s: bil(abs(s["fnet"])))
            add(f"- Bán ròng: {md}", f"🔴 {tg}")

    if sg:
        add("")
        add("## Tín hiệu kỹ thuật", "\n<b>Tín hiệu kỹ thuật</b>")
        for k, cs in sg.items():
            name = sig_names.get(k, k)
            md = ", ".join(f"[{c}]({link(c)})" for c in cs)
            tg = ", ".join(f'<a href="{esc(link(c))}">{esc(c)}</a>' for c in cs)
            add(f"- {name}: {md}", f"• {esc(name)}: {tg}")

    if ev:
        add("")
        add("## Sự kiện quyền 7 ngày tới", "\n<b>Sự kiện quyền 7 ngày tới</b>")
        for e in ev:
            v = e.get("value")
            extra = f" ({vn(v)}đ/cp)" if e.get("type") == "DIVIDEND" and v else ""
            t = f"{_dmy(e['d'])} {e['c']}: {e['label']}{extra}"
            add(f"- {t}", f"• {esc(t)}")

    add("")
    add(f"Xem chi tiết: {site}", f'🔎 <a href="{esc(site)}">Mở VNViz</a>')
    add(f"_{DISCLAIMER}_", f"<i>{esc(DISCLAIMER)}</i>")

    md = "\n".join(m for m, _ in lines).strip() + "\n"
    tg = "\n".join(t for _, t in lines).strip()
    if len(tg) > 4096:  # giới hạn một tin nhắn Telegram
        tg = tg[:4000].rsplit("\n", 1)[0] + f'\n…\n<a href="{esc(site)}">Xem đầy đủ</a>'
    return {"date": as_of, "md": md, "tg": tg}


# ---------- đọc/ghi và gửi ----------
def load():
    with open(os.path.join(DATA, "market.json"), encoding="utf-8") as f:
        market = json.load(f)
    events = []
    p = os.path.join(DATA, "events.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            events = json.load(f)
    return market, events


def write(b):
    out = os.path.join(DATA, "brief")
    os.makedirs(out, exist_ok=True)
    for name, text in ((f"{b['date']}.md", b["md"]), ("latest.md", b["md"]), ("latest.html.txt", b["tg"])):
        with open(os.path.join(out, name), "w", encoding="utf-8") as f:
            f.write(text)
    days = sorted(f[:-3] for f in os.listdir(out) if f.endswith(".md") and f != "latest.md")
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump(days[::-1], f)
    return out


def send_telegram(text, token, chat):
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "parse_mode": "HTML",
                                   "disable_web_page_preview": "true"}).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data)
    with urllib.request.urlopen(req, timeout=30) as r:
        res = json.load(r)
    if not res.get("ok"):
        raise RuntimeError(f"Telegram từ chối: {res.get('description')}")


def main(argv):
    market, events = load()
    b = build(market, events)
    out = write(b)
    print(f"Đã ghi bản tin phiên {b['date']} vào {out}")
    if "--send" in argv:
        token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
        if not token or not chat:
            print("Bỏ qua gửi Telegram: chưa đặt TELEGRAM_BOT_TOKEN và TELEGRAM_CHAT_ID")
            return
        today = dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date().isoformat()
        if b["date"] != today and "--force" not in argv:
            print(f"Bỏ qua gửi Telegram: dữ liệu là phiên {b['date']}, không phải hôm nay (ngày nghỉ?)")
            return
        send_telegram(b["tg"], token, chat)
        print("Đã gửi Telegram")


if __name__ == "__main__":
    main(sys.argv[1:])
