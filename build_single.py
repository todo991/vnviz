#!/usr/bin/env python3
"""Đóng gói VNViz thành MỘT file HTML để chia sẻ (mở trực tiếp, không cần máy chủ).

Gồm: CSS, JS, dữ liệu thị trường, lịch sử 1 năm, sự kiện, cổ đông, báo cáo tài chính, hồ sơ,
dòng tiền và tin tức (nén gzip + base64). Mỗi mã giữ 12 tin mới nhất cho nhẹ.
Lịch sử đầy đủ từ 2013 không đưa vào (quá lớn); biểu đồ dùng lịch sử 1 năm.
Chạy:  python3 build_single.py  ->  dist/vnviz-dashboard.html
"""
import base64, glob, gzip, json, os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "dist", "vnviz-dashboard.html")

SHIM = """<script>
// Phục vụ các file data/... từ gói dữ liệu nhúng trong trang.
(function () {
  const B64 = "%s";
  let bundle = null;
  const load = () => bundle || (bundle = new Response(new Blob([Uint8Array.from(atob(B64), c => c.charCodeAt(0))]).stream()
    .pipeThrough(new DecompressionStream('gzip'))).json());
  const orig = window.fetch.bind(window);
  window.fetch = (u, ...a) => {
    const k = String(u).replace(/^\\.?\\//, '');
    if (!k.startsWith('data/')) return orig(u, ...a);
    return load().then(b => b[k] != null ? new Response(b[k], {headers: {'content-type': 'application/json'}}) : new Response('', {status: 404}));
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


def build():
    html = read("index.html")
    inline_js = lambda name: "<script>\n" + read(name).replace("</script", "<\\/script") + "\n</script>"
    html = html.replace('<link rel="stylesheet" href="app.css">', "<style>\n" + read("app.css") + "\n</style>")
    html = html.replace('<script src="lib.js"></script>', SHIM % bundle() + "\n" + inline_js("lib.js"))
    for name in re.findall(r'<script src="([\w.]+\.js)"></script>', html):
        html = html.replace(f'<script src="{name}"></script>', inline_js(name))
    assert '<script src=' not in html and 'href="app.css"' not in html
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    return OUT


if __name__ == "__main__":
    p = build()
    print(p, f"{os.path.getsize(p) / 2**20:.1f} MB")
