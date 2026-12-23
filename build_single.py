#!/usr/bin/env python3
"""Đóng gói VNViz thành MỘT file HTML để chia sẻ (mở trực tiếp, không cần máy chủ).

Gồm: CSS, JS, dữ liệu thị trường, sự kiện, cổ đông, báo cáo tài chính, hồ sơ, dòng tiền và tin tức
(nén gzip + base64). Mỗi mã giữ 12 tin mới nhất cho nhẹ.
Lịch sử giá đầy đủ (data/full) nằm cuối trang, đóng gói nhị phân theo nhóm mã (history.pack), chỉ giải nén khi mở mã đó.
Chạy:  python3 build_single.py  ->  dist/vnviz-dashboard.html
"""
import base64, glob, gzip, json, os, re
from concurrent.futures import ProcessPoolExecutor

import history

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "dist", "vnviz-dashboard.html")

SHIM = """<script>
// Phục vụ các file data/... từ gói dữ liệu nhúng trong trang.
(function () {
  const B64 = "%s";
  let bundle = null;
  const gunzip = b64 => new Response(new Blob([Uint8Array.from(atob(b64), c => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip')));
  const load = () => bundle || (bundle = gunzip(B64).json());
  // Các nhóm lịch sử nằm cuối trang nên có thể chưa đọc xong khi mã đầu tiên được mở.
  const parsed = new Promise(ok => document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', ok) : ok());
  const full = async key => {
    await parsed;
    const el = document.getElementById('full-' + key); if (!el) return null;
    const {m, b} = JSON.parse(el.textContent), u = new Uint8Array(await gunzip(b).arrayBuffer());
    let p = 0;
    const next = () => { let n = 0, k = 1, x; do { x = u[p++]; n += (x & 127) * k; k *= 128; } while (x > 127); return n %% 2 ? -(n + 1) / 2 : n / 2; };
    const S = ['dd', 'o', 'h', 'l', 'c', 'v', 'f'], g = {};
    for (const [c, t0, , q] of m) g[c] = q === 100 ? {t0} : {t0, q};
    for (const s of S) for (const [c, , n] of m) { const a = g[c][s] = new Array(n); for (let i = 0; i < n; i++) a[i] = next(); }
    for (const [c, , n] of m) { const e = g[c]; let prev = 0; for (let i = 0; i < n; i++) { e.o[i] += prev; e.c[i] += prev; e.h[i] += Math.max(e.o[i], e.c[i]); e.l[i] = Math.min(e.o[i], e.c[i]) - e.l[i]; prev = e.c[i]; } }
    return JSON.stringify(g);
  };
  const orig = window.fetch.bind(window);
  window.fetch = (u, ...a) => {
    const k = String(u).replace(/^\\.?\\//, '');
    if (!k.startsWith('data/')) return orig(u, ...a);
    const f = /^data\\/full\\/(\\w+)\\.json$/.exec(k);
    return (f ? full(f[1]) : load().then(b => b[k])).then(t => t != null ? new Response(t, {headers: {'content-type': 'application/json'}}) : new Response('', {status: 404}));
  };
})();
</script>"""


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        return f.read()


def bundle():
    # File nào chưa có (ví dụ chưa chạy fetch_more.py) thì bỏ qua: trang tự hiện "chưa có dữ liệu".
    paths = [f"data/{n}.json" for n in ("market", "events", "flow", "news", "insider")]
    for d in ("hist", "fin", "info", "tin") if glob.glob(os.path.join(ROOT, "data", "info", "*.json")) else ("hist", "holders"):
        paths += sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "data", d, "*.json")))
    data = {p: read(p) for p in paths if os.path.exists(os.path.join(ROOT, p))}
    for p in data:
        if p.startswith("data/tin/"):
            data[p] = json.dumps({c: a[:12] for c, a in json.loads(data[p]).items()}, ensure_ascii=False, separators=(",", ":"))
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.b64encode(gzip.compress(raw, 9)).decode()


def full_tag(path):
    with open(path, encoding="utf-8") as f:
        meta, data = history.pack(json.load(f))
    key = os.path.basename(path)[:-5]
    return f'<script type="application/json" id="full-{key}">' + json.dumps({"m": meta, "b": base64.b64encode(data).decode()}, separators=(",", ":")) + "</script>"


def full_tags():
    paths = [p for p in sorted(glob.glob(os.path.join(ROOT, "data", "full", "*.json"))) if not os.path.basename(p).startswith("_")]
    with ProcessPoolExecutor() as ex:
        return "\n".join(ex.map(full_tag, paths, chunksize=8))


def build():
    html = read("index.html")
    inline_js = lambda name: "<script>\n" + read(name).replace("</script", "<\\/script") + "\n</script>"
    html = html.replace('<link rel="stylesheet" href="app.css">', "<style>\n" + read("app.css") + "\n</style>")
    html = html.replace('<script src="lib.js"></script>', SHIM % bundle() + "\n" + inline_js("lib.js"))
    for name in re.findall(r'<script src="([\w.]+\.js)"></script>', html):
        html = html.replace(f'<script src="{name}"></script>', inline_js(name))
    assert html.count("</body>") == 1
    html = html.replace("</body>", full_tags() + "\n</body>")
    assert '<script src=' not in html and 'href="app.css"' not in html
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    return OUT


if __name__ == "__main__":
    p = build()
    print(p, f"{os.path.getsize(p) / 2**20:.1f} MB")
