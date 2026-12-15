"""Tải JSON/CSV qua HTTPS, có thử lại. Chỉ dùng thư viện chuẩn."""
import json
import sys
import time
import urllib.parse
import urllib.request

UA = "stock-report-flow/0.1"


def get_text(url, params=None, tries=4, timeout=120, safe=":~,", headers=None):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, safe=safe)
    url = urllib.parse.quote(url, safe=":/?&=%#~,+@;!$'()*[]")  # đường dẫn có chữ tiếng Việt
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            last = e
            print(f"  thử lại {url[:90]}… ({e})", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"Không tải được {url}: {last}")


def get_json(url, params=None, **kw):
    return json.loads(get_text(url, params, **kw))
