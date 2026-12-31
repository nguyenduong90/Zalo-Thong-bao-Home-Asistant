"""Zalo Bot Việt. Only the paired private chat can request data."""
import hashlib
import hmac
import json
import logging
import os
import re
import sys
import threading
import time
from collections import deque
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from zoneinfo import ZoneInfo

from reports import Reports, normalize

LOG = logging.getLogger("zalo")
ID = re.compile(r"[A-Za-z0-9_.-]{1,128}")
HELP = """Zalo Bot Việt
ping • giờ • trạng thái • danh sách
xem <tên>
<tên> hôm nay / hôm qua / hôm kia
so sánh <tên> hôm qua và hôm kia
làm mới  —  xóa ngữ cảnh"""


class Error(Exception):
    """Only pass constant codes here. A raw HTTP error could reveal credentials."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(url, data=None, auth=None, timeout=15):
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + auth
    body = json.dumps(data).encode() if data is not None else None
    try:
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request(url, body, headers), timeout=timeout) as resp:
            if resp.status == 204:
                raise Error("204")
            raw = resp.read(8_000_001)
            if len(raw) > 8_000_000:
                raise Error("too_large")
            return json.loads(raw)
    except HTTPError as exc:
        exc.close()
        raise Error(str(exc.code)) from None
    except Error:
        raise
    except Exception:
        raise Error("network") from None


def zalo(token, method, **fields):
    url = f"https://bot-api.zaloplatforms.com/bot{token}/{method}"
    try:
        raw = request(url, fields, timeout=36 if method == "getUpdates" else 15)
        if not isinstance(raw, dict):
            raise Error("invalid_reply")
        if raw.get("ok") is not True:
            code = str(raw.get("error_code"))
            if method == "getUpdates" and "timeout" in str(raw.get("description")).lower():
                return {}
            raise Error(code if code in ("401", "403", "408", "409", "429") else "api")
        result = raw.get("result") or {}
        if not isinstance(result, dict):
            raise Error("invalid_reply")
        if method == "sendMessage" and not result.get("message_id"):
            raise Error("unconfirmed")
        return result
    except Error as exc:
        if method == "getUpdates" and str(exc) in ("204", "408"):
            return {}
        raise


def home(path, data=None):
    return request("http://supervisor/core/api/" + path, data,
                   os.environ["SUPERVISOR_TOKEN"], 65 if data else 18)


def private_event(event):
    if not isinstance(event, dict) or event.get("event_name") != "message.text.received":
        return None
    msg = event.get("message")
    if not isinstance(msg, dict):
        return None
    chat, sender = msg.get("chat"), msg.get("from")
    if not isinstance(chat, dict) or not isinstance(sender, dict):
        return None
    user, mid, text = chat.get("id"), msg.get("message_id"), msg.get("text")
    if (chat.get("chat_type") != "PRIVATE" or sender.get("is_bot") is not False
            or not isinstance(user, str) or not ID.fullmatch(user) or user != sender.get("id")
            or not isinstance(mid, str) or not mid or not isinstance(text, str)
            or not text.strip() or len(text) > 2000):
        return None
    return user, mid, text.strip()


class Pair:
    def __init__(self, path, bot_id, code):
        self.path = path
        self.code = code
        self.key = hashlib.sha256(f"{bot_id}:{code}".encode()).hexdigest()
        self.owner = None
        self.deadline = time.monotonic() + 600
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            if saved["key"] == self.key and ID.fullmatch(saved["owner"]):
                self.owner = saved["owner"]
            else:
                path.unlink()

    def accept(self, user, text):
        if self.owner or time.monotonic() > self.deadline:
            return False
        if not hmac.compare_digest(text.encode(), ("/ghep " + self.code).encode()):
            return False
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"owner": user, "key": self.key}), encoding="utf-8")
        tmp.chmod(0o600)
        tmp.replace(self.path)
        self.owner = user
        LOG.info("Đã ghép một tài khoản riêng.")
        return True


class Bot:
    def __init__(self, cfg, pair, ha=home, api=zalo):
        self.pair = pair
        self.api = api
        self.token = cfg["bot_token"]
        self.ha = ha
        self.zone = ZoneInfo(cfg["timezone"])
        self.agent = cfg.get("agent_id", "").strip()
        self.reports = Reports(cfg["entities"], ha)
        self.seen = deque(maxlen=256)
        self.lock = threading.Lock()
        self.session = None
        self.last = 0

    def send(self, text):
        if not self.pair.owner:
            LOG.warning("Chưa ghép chủ. Bỏ qua thông báo.")
            return
        with self.lock:
            while text:
                cut = len(text)
                if cut > 1900:
                    cut = text.rfind("\n", 900, 1900)
                    if cut < 0:
                        cut = 1900
                self.api(self.token, "sendMessage", chat_id=self.pair.owner, text=text[:cut])
                text = text[cut:].lstrip("\n")
                if text:
                    time.sleep(0.4)

    def answer(self, text):
        now = datetime.now(self.zone)
        cmd = normalize(text.lstrip("/"))
        if time.monotonic() - self.last >= 900 or cmd in ("lam moi", "new"):
            self.session = None
            self.reports.previous = None
        self.last = time.monotonic()
        if cmd in ("lam moi", "new"):
            return "Đã xóa ngữ cảnh."
        if cmd in ("start", "menu", "help", "tro giup"):
            return HELP + ("\n/ai <câu hỏi>  —  gọi trợ lý" if self.agent else "")
        if cmd in ("gio", "time"):
            return now.strftime("%H:%M:%S • %d/%m/%Y")
        if cmd in ("ping", "trang thai", "status"):
            self.ha("")
            if cmd == "ping":
                return f"Home Assistant đang hoạt động • {now:%H:%M:%S}"
            return "Home Assistant đang hoạt động.\n" + self.reports.status()
        if cmd == "danh sach":
            return self.reports.names()
        if text.startswith("/ai ") and self.agent:
            data = {"agent_id": self.agent, "language": "vi", "text": text[4:].strip()}
            if self.session:
                data["conversation_id"] = self.session
            reply = self.ha("conversation/process", data)
            answer = reply["response"]["speech"]["plain"]["speech"]
            if not isinstance(answer, str) or not answer.strip():
                raise Error("empty_answer")
            self.session = reply.get("conversation_id")
            return answer.strip()
        return self.reports.ask(text, now)

    def receive(self, event):
        incoming = private_event(event)
        if not incoming:
            return
        user, mid, text = incoming
        if (user, mid) in self.seen:
            return
        if not self.pair.owner:
            if self.pair.accept(user, text):
                self.seen.append((user, mid))
                self.send("Ghép thành công. Nhắn menu để xem lệnh.")
            return
        if user != self.pair.owner or text.startswith("/ghep"):
            return
        self.seen.append((user, mid))
        try:
            answer = self.answer(text)
        except Exception:
            LOG.warning("Không đọc được dữ liệu hoặc phản hồi của Home Assistant.")
            answer = "Chưa lấy được dữ liệu. Kiểm tra Home Assistant, Recorder và cấu hình."
        self.send(answer)

    def notifications(self, stream):
        for line in stream:
            try:
                obj = json.loads(line)
                text = obj.get("message") if isinstance(obj, dict) else None
                if not isinstance(text, str) or not 1 <= len(text.strip()) <= 8000:
                    raise ValueError
                self.send(text.strip())
            except Exception:
                LOG.warning("Thông báo không hợp lệ hoặc chưa gửi được.")

    def run(self):
        threading.Thread(target=self.notifications, args=(sys.stdin,), daemon=True).start()
        LOG.info("Đang nhận tin riêng." if self.pair.owner else
                 "Chờ ghép trong 10 phút. Nhắn riêng /ghep kèm mã đã cấu hình.")
        warned = False
        while True:
            if not self.pair.owner and time.monotonic() > self.pair.deadline:
                if not warned:
                    LOG.warning("Hết thời gian ghép. Đổi mã và khởi động lại ứng dụng.")
                    warned = True
                time.sleep(30)
                continue
            try:
                event = self.api(self.token, "getUpdates", timeout="25")
                self.receive(event)
                time.sleep(0.3 if event else 1)
            except Error as exc:
                LOG.warning("Zalo chưa xác nhận yêu cầu (%s).", exc)
                time.sleep(300 if str(exc) in ("401", "403", "409") else 30)
            except Exception:
                LOG.warning("Lỗi xử lý sự kiện. Thử lại sau 30 giây.")
                time.sleep(30)


def main():
    cfg = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))
    token, code = cfg["bot_token"].strip(), cfg["pairing_code"]
    cfg["bot_token"] = token
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{12,512}", token):
        raise ValueError
    if not re.fullmatch(r"[A-Za-z0-9]{16,64}", code) or code == token:
        raise ValueError
    if not os.environ.get("SUPERVISOR_TOKEN"):
        raise ValueError
    while True:
        try:
            identity = zalo(token, "getMe")
            if not identity.get("id"):
                raise ValueError
            break
        except Error as exc:
            LOG.warning("Chưa xác minh được bot (%s). Kiểm tra token và mạng.", exc)
            time.sleep(60)
    pair = Pair(Path("/data/owner.json"), identity["id"], code)
    Bot(cfg, pair).run()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        main()
    except Exception:
        LOG.error("Không khởi động được. Kiểm tra token, mã ghép, múi giờ và tên thiết bị.")
        sys.exit(1)
