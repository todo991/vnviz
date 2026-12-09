"""Bot Zalo chuyển tin từ kênh Telegram.

Chạy:
    python3 -m zalo_bot run          # nhận lệnh + tự chuyển tin mới (chạy liên tục)
    python3 -m zalo_bot once         # cào một lần, gửi tin mới cho người đăng ký rồi thoát
    python3 -m zalo_bot thu <kênh>   # xem thử bài cào được, không gửi Zalo

Cấu hình bằng biến môi trường (xem zalo_bot/README.md).
"""
import json
import os
import sys
import threading
import time
import traceback

from . import telegram
from .zalo import ZaloBot, ZaloError, parse_update

HELP = (
    "Bot tin tức từ Telegram\n"
    "/dangky: nhận tin mới tự động\n"
    "/huy: ngừng nhận tin\n"
    "/tin [kênh] [số bài]: xem bài mới nhất\n"
    "/kenh: danh sách kênh đang theo dõi\n"
    "/themkenh <kênh>, /xoakenh <kênh>: quản trị viên thêm/bớt kênh\n"
    "/id: xem mã chat của bạn"
)


def env_list(name):
    return [x.strip() for x in os.environ.get(name, "").replace(";", ",").split(",") if x.strip()]


class State:
    """Lưu trạng thái vào file JSON: kênh và bài cuối đã gửi, người đăng ký."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.data = {"channels": {}, "subscribers": []}
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                self.data.update(json.load(f))

    def save(self):
        if not self.path:
            return
        with self.lock:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)

    @property
    def channels(self):
        return self.data["channels"]

    @property
    def subscribers(self):
        return self.data["subscribers"]


def matches(text, keywords):
    if not keywords:
        return True
    low = text.lower()
    return any(k.lower() in low for k in keywords)


def format_post(post, max_len=1500):
    text = post["text"] or "(bài không có chữ: ảnh/video)"
    if len(text) > max_len:
        text = text[:max_len].rsplit(" ", 1)[0] + "…"
    return f"📰 {post['channel']}\n{text}\n\n🔗 {post['url']}"


class TinBot:
    def __init__(self, zalo, state, keywords=(), admins=(), fixed_chats=(), send_photos=False, fetch=None):
        self.zalo = zalo
        self.state = state
        self.keywords = list(keywords)
        self.admins = {str(a) for a in admins}
        self.fixed_chats = [str(c) for c in fixed_chats]
        self.send_photos = send_photos
        self.fetch = fetch or telegram.fetch_channel

    # ---------- chuyển tin ----------
    def recipients(self):
        with self.state.lock:
            return list(dict.fromkeys(self.fixed_chats + self.state.subscribers))

    def deliver(self, chat_id, post):
        if self.send_photos and post.get("photo"):
            try:
                self.zalo.send_photo(chat_id, post["photo"])
            except ZaloError as e:
                print(f"[zalo] gửi ảnh lỗi ({chat_id}): {e}", file=sys.stderr)
        self.zalo.send_message(chat_id, format_post(post))

    def check_channels(self):
        """Cào mọi kênh, gửi bài mới. Lần đầu gặp một kênh chỉ ghi nhận, không gửi bài cũ.
        Trả về số bài đã chuyển."""
        sent = 0
        with self.state.lock:
            channels = dict(self.state.channels)
        for ch, last in channels.items():
            try:
                posts = self.fetch(ch)
            except Exception as e:
                print(f"[telegram] lỗi cào {ch}: {e}", file=sys.stderr)
                continue
            if not posts:
                continue
            newest = posts[-1]["id"]
            if last is None:
                with self.state.lock:
                    self.state.channels[ch] = newest
                print(f"[telegram] {ch}: bắt đầu theo dõi từ bài {newest}")
                continue
            fresh = [p for p in posts if p["id"] > last and matches(p["text"], self.keywords)]
            for p in fresh:
                for chat in self.recipients():
                    try:
                        self.deliver(chat, p)
                    except ZaloError as e:
                        print(f"[zalo] gửi lỗi ({chat}): {e}", file=sys.stderr)
                sent += 1
            with self.state.lock:
                if ch in self.state.channels:
                    self.state.channels[ch] = max(newest, last)
        self.state.save()
        return sent

    # ---------- lệnh ----------
    def is_admin(self, user_id):
        return str(user_id) in self.admins

    def handle(self, msg):
        """Xử lý một tin nhắn, trả về câu trả lời (hoặc None nếu không phải lệnh)."""
        text = msg["text"]
        if not text.startswith("/"):
            return None
        parts = text.split()
        cmd = parts[0].lower().split("@")[0]
        args = parts[1:]
        chat = msg["chat_id"]

        if cmd in ("/start", "/help", "/trogiup"):
            return HELP
        if cmd == "/id":
            return f"Mã chat: {chat}\nMã người dùng: {msg['user_id']}"
        if cmd in ("/dangky", "/subscribe"):
            with self.state.lock:
                if chat in self.state.subscribers:
                    return "Bạn đã đăng ký rồi."
                self.state.subscribers.append(chat)
            self.state.save()
            return "Đã đăng ký. Tin mới từ các kênh sẽ được gửi tự động. Gõ /huy để ngừng."
        if cmd in ("/huy", "/unsubscribe"):
            with self.state.lock:
                if chat not in self.state.subscribers:
                    return "Bạn chưa đăng ký."
                self.state.subscribers.remove(chat)
            self.state.save()
            return "Đã huỷ đăng ký."
        if cmd == "/kenh":
            with self.state.lock:
                chs = list(self.state.channels)
            if not chs:
                return "Chưa theo dõi kênh nào."
            kw = f"\nLọc theo từ khoá: {', '.join(self.keywords)}" if self.keywords else ""
            return "Kênh đang theo dõi:\n" + "\n".join(f"• t.me/{c}" for c in chs) + kw
        if cmd == "/tin":
            return self.cmd_tin(args)
        if cmd in ("/themkenh", "/xoakenh"):
            if not self.is_admin(msg["user_id"]):
                return "Chỉ quản trị viên được dùng lệnh này (đặt mã người dùng vào ZALO_ADMIN_IDS, xem bằng /id)."
            if not args:
                return f"Cách dùng: {cmd} <tên kênh hoặc link t.me>"
            ch = telegram.normalize_channel(args[0])
            if not ch:
                return "Tên kênh không hợp lệ."
            with self.state.lock:
                if cmd == "/themkenh":
                    if ch in self.state.channels:
                        return f"Đã theo dõi {ch} rồi."
                    self.state.channels[ch] = None
                    reply = f"Đã thêm kênh {ch}. Bài mới từ giờ sẽ được chuyển."
                else:
                    if self.state.channels.pop(ch, "missing") == "missing":
                        return f"Không có kênh {ch}."
                    reply = f"Đã bỏ kênh {ch}."
            self.state.save()
            return reply
        return "Không rõ lệnh. Gõ /help để xem danh sách lệnh."

    def cmd_tin(self, args):
        n = 3
        ch_arg = None
        for a in args:
            if a.isdigit():
                n = max(1, min(int(a), 10))
            else:
                ch_arg = a
        with self.state.lock:
            chs = [telegram.normalize_channel(ch_arg)] if ch_arg else list(self.state.channels)
        chs = [c for c in chs if c]
        if not chs:
            return "Chưa theo dõi kênh nào. Gõ /tin <kênh> để xem một kênh bất kỳ."
        posts = []
        for ch in chs:
            try:
                posts += self.fetch(ch)
            except Exception as e:
                posts.append({"channel": ch, "id": 0, "text": f"(lỗi tải kênh: {e})", "url": f"https://t.me/{ch}", "date": ""})
        posts.sort(key=lambda p: p.get("date") or "", reverse=True)
        posts = posts[:n]
        if not posts:
            return "Không có bài nào."
        return "\n\n———\n\n".join(format_post(p, 600) for p in posts)

    def on_update(self, update):
        msg = parse_update(update)
        if not msg:
            return
        reply = self.handle(msg)
        if reply:
            self.zalo.send_message(msg["chat_id"], reply)

    # ---------- vòng lặp ----------
    def poll_forever(self, stop):
        while not stop.is_set():
            try:
                for u in self.zalo.get_updates(timeout=30):
                    try:
                        self.on_update(u)
                    except Exception:
                        traceback.print_exc()
            except Exception as e:
                print(f"[zalo] getUpdates lỗi: {e}", file=sys.stderr)
                stop.wait(5)

    def scrape_forever(self, stop, interval):
        while not stop.is_set():
            try:
                n = self.check_channels()
                if n:
                    print(f"[bot] đã chuyển {n} bài mới")
            except Exception:
                traceback.print_exc()
            stop.wait(interval)


def build_from_env():
    token = os.environ.get("ZALO_BOT_TOKEN", "")
    state = State(os.environ.get("BOT_STATE_FILE", "zalo_bot_state.json"))
    for ch in env_list("TG_CHANNELS"):
        c = telegram.normalize_channel(ch)
        if c and c not in state.channels:
            state.channels[c] = None
    bot = TinBot(
        ZaloBot(token),
        state,
        keywords=env_list("TG_KEYWORDS"),
        admins=env_list("ZALO_ADMIN_IDS"),
        fixed_chats=env_list("ZALO_CHAT_IDS"),
        send_photos=os.environ.get("SEND_PHOTOS", "0") == "1",
    )
    return bot


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    mode = argv[0] if argv else "run"
    if mode == "thu":
        if len(argv) < 2:
            sys.exit("Cách dùng: python3 -m zalo_bot thu <kênh>")
        for p in telegram.fetch_channel(argv[1])[-5:]:
            print(format_post(p), "\n")
        return
    bot = build_from_env()
    if mode == "once":
        n = bot.check_channels()
        print(f"Đã chuyển {n} bài mới tới {len(bot.recipients())} người nhận.")
        return
    if mode != "run":
        sys.exit(__doc__)
    me = bot.zalo.get_me()
    print(f"Bot: {me}")
    interval = int(os.environ.get("CHECK_INTERVAL", "300"))
    stop = threading.Event()
    threading.Thread(target=bot.poll_forever, args=(stop,), daemon=True).start()
    try:
        bot.scrape_forever(stop, interval)
    except KeyboardInterrupt:
        stop.set()
