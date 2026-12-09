"""Cào bài đăng từ kênh Telegram công khai qua trang xem trước t.me/s/<kênh>.

Không cần tài khoản hay API key của Telegram: trang t.me/s/ là HTML công khai,
mỗi lần trả về khoảng 20 bài mới nhất của kênh.
"""
import re
import urllib.request
from html.parser import HTMLParser

USER_AGENT = "Mozilla/5.0 (compatible; tin-bot/1.0)"
VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr"}
BG_URL = re.compile(r"background-image:\s*url\(['\"]?([^'\")]+)")


def normalize_channel(name):
    """'@abc', 'https://t.me/abc', 't.me/s/abc/123' -> 'abc'."""
    s = name.strip()
    s = re.sub(r"^(https?://)?(www\.)?(t|telegram)\.me/", "", s)
    s = re.sub(r"^s/", "", s)
    s = s.lstrip("@").split("/")[0].split("?")[0]
    return s if re.fullmatch(r"[A-Za-z0-9_]{3,64}", s) else ""


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.posts = []
        self.depth = 0
        self.post = None
        self.post_depth = None
        self.text_depth = None
        self.reply_depth = None

    def _classes(self, attrs):
        return (attrs.get("class") or "").split()

    def handle_starttag(self, tag, attrs_list):
        attrs = dict(attrs_list)
        cls = self._classes(attrs)
        if tag == "br":
            if self.text_depth is not None:
                self.post["parts"].append("\n")
            return
        void = tag in VOID
        if not void:
            self.depth += 1
        if tag == "div" and "tgme_widget_message" in cls and attrs.get("data-post"):
            self.post = {"post": attrs["data-post"], "parts": [], "date": "", "photo": ""}
            self.post_depth = self.depth
            self.posts.append(self.post)
            return
        if self.post is None:
            return
        if "tgme_widget_message_reply" in cls and self.reply_depth is None and not void:
            self.reply_depth = self.depth
        if self.reply_depth is not None:
            return
        if "tgme_widget_message_text" in cls and self.text_depth is None and not self.post["parts"] and not void:
            self.text_depth = self.depth
        if "tgme_widget_message_photo_wrap" in cls and not self.post["photo"]:
            m = BG_URL.search(attrs.get("style") or "")
            if m:
                self.post["photo"] = m.group(1)
        if tag == "time" and attrs.get("datetime") and not self.post["date"]:
            self.post["date"] = attrs["datetime"]
        if tag == "a" and self.text_depth is not None:
            self.post.setdefault("links", []).append(attrs.get("href") or "")

    def handle_startendtag(self, tag, attrs_list):
        # <br/>, <img .../>: không thay đổi độ sâu
        if tag == "br":
            if self.text_depth is not None:
                self.post["parts"].append("\n")
            return
        if tag in VOID:
            self.handle_starttag(tag, attrs_list)
            return
        self.handle_starttag(tag, attrs_list)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if self.text_depth is not None and self.depth == self.text_depth:
            self.text_depth = None
        if self.reply_depth is not None and self.depth == self.reply_depth:
            self.reply_depth = None
        if self.post_depth is not None and self.depth == self.post_depth:
            self.post = None
            self.post_depth = None
        self.depth -= 1

    def handle_data(self, data):
        if self.text_depth is not None:
            self.post["parts"].append(data)


def parse_channel_html(html, channel=""):
    """Trả về danh sách bài, cũ trước mới sau:
    {"channel", "id", "text", "date", "photo", "url"}."""
    p = _Parser()
    p.feed(html)
    p.close()
    out = []
    for raw in p.posts:
        ch, _, num = raw["post"].partition("/")
        if not num.isdigit():
            continue
        text = "".join(raw["parts"])
        text = re.sub(r"[ \t ]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        out.append({
            "channel": ch or channel,
            "id": int(num),
            "text": text,
            "date": raw["date"],
            "photo": raw["photo"],
            "url": f"https://t.me/{ch or channel}/{num}",
        })
    out.sort(key=lambda x: x["id"])
    return out


def fetch_channel(channel, timeout=20, opener=None):
    """Tải và phân tích t.me/s/<kênh>. opener dùng để thay thế khi kiểm thử."""
    ch = normalize_channel(channel)
    if not ch:
        raise ValueError(f"Tên kênh không hợp lệ: {channel!r}")
    url = f"https://t.me/s/{ch}"
    if opener:
        html = opener(url)
    else:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            html = r.read().decode("utf-8", "replace")
    return parse_channel_html(html, ch)
