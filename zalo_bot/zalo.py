"""Gọi Zalo Bot API (bot tạo bằng Zalo Bot Creator, token dạng 123456:abc...).

API kiểu Telegram: POST JSON tới https://bot-api.zapps.me/bot<TOKEN>/<method>,
phản hồi {"ok": true, "result": ...} hoặc {"ok": false, "error_code", "description"}.
"""
import json
import urllib.error
import urllib.request

API_BASE = "https://bot-api.zapps.me"
MAX_TEXT = 2000  # giới hạn ký tự một tin nhắn văn bản


class ZaloError(Exception):
    def __init__(self, code, description):
        super().__init__(f"Zalo API lỗi {code}: {description}")
        self.code = code
        self.description = description


def split_text(text, limit=MAX_TEXT):
    """Cắt văn bản dài thành nhiều tin, ưu tiên cắt ở xuống dòng rồi khoảng trắng."""
    text = text.strip()
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = text.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    return chunks


def _http_post(url, payload, timeout):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            return json.loads(body)
        except ValueError:
            return {"ok": False, "error_code": e.code, "description": body[:200]}


class ZaloBot:
    def __init__(self, token, post=None, base=API_BASE):
        if not token:
            raise ValueError("Thiếu token bot Zalo (biến môi trường ZALO_BOT_TOKEN)")
        self.token = token
        self.base = base.rstrip("/")
        self._post = post or _http_post  # thay được khi kiểm thử

    def call(self, method, payload=None, timeout=30):
        res = self._post(f"{self.base}/bot{self.token}/{method}", payload or {}, timeout)
        if not res.get("ok"):
            raise ZaloError(res.get("error_code"), res.get("description") or res.get("message"))
        return res.get("result")

    def get_me(self):
        return self.call("getMe")

    def get_updates(self, timeout=30):
        """Long polling. Trả về danh sách update (rỗng nếu hết thời gian chờ).
        Lưu ý: không dùng được khi bot đang đặt webhook."""
        try:
            res = self.call("getUpdates", {"timeout": str(timeout)}, timeout=timeout + 15)
        except ZaloError as e:
            if e.code == 408:  # hết thời gian chờ, không có tin mới
                return []
            raise
        if not res:
            return []
        return res if isinstance(res, list) else [res]

    def send_message(self, chat_id, text):
        for part in split_text(text):
            self.call("sendMessage", {"chat_id": chat_id, "text": part})

    def send_photo(self, chat_id, photo_url, caption=""):
        payload = {"chat_id": chat_id, "photo": photo_url}
        if caption:
            payload["caption"] = caption[:MAX_TEXT]
        return self.call("sendPhoto", payload)

    def delete_webhook(self):
        return self.call("deleteWebhook")


def parse_update(update):
    """Rút gọn một update thành {"chat_id", "user_id", "name", "text"} hoặc None."""
    msg = (update or {}).get("message") or {}
    chat = msg.get("chat") or {}
    sender = msg.get("from") or {}
    chat_id = chat.get("id") or sender.get("id")
    if not chat_id:
        return None
    return {
        "chat_id": str(chat_id),
        "user_id": str(sender.get("id") or chat_id),
        "name": sender.get("display_name") or sender.get("name") or "",
        "text": (msg.get("text") or "").strip(),
    }
