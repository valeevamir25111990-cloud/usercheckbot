import os, re, time, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse
import requests

TOKEN = "9212444212:AAGRcmVBnQxzo8NP0HxjJgW_npO4HuxfJXA"
API = f"https://api.telegram.org/bot{TOKEN}"

MENU = {
    "keyboard": [[{"text": "🔍 Проверить"}], [{"text": "❓ Помощь"}]],
    "resize_keyboard": True,
    "is_persistent": True,
}


def get_updates(offset=None):
    try:
        r = requests.get(f"{API}/getUpdates", params={"timeout": 25, "offset": offset}, timeout=35)
        r.raise_for_status()
        return r.json().get("result", [])
    except Exception as e:
        print("getUpdates error:", e, flush=True)
        time.sleep(2)
        return []


def send(chat_id, text, reply_markup=None):
    try:
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                   "disable_web_page_preview": True}
        if reply_markup:
            payload["reply_markup"] = reply_markup
        requests.post(f"{API}/sendMessage", json=payload, timeout=20)
    except Exception as e:
        print("send error:", e, flush=True)


def check_username(username: str):
    u = username.strip().lstrip("@")
    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", u):
        return "invalid", u

    url = f"https://t.me/{u}"
    try:
        r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    except Exception as e:
        print("t.me error:", e, flush=True)
        return "error", u

    if r.status_code == 404:
        return "free", u

    text = r.text.lower()

    if "if you have telegram, you can contact" in text and "right away" in text:
        return "free", u

    if re.search(r'property="og:title"', r.text) or "tgme_page_title" in r.text:
        return "taken", u

    if f"@{u}".lower() in text and ("tgme_page_extra" in text or "tgme_page_description" in text):
        return "taken", u

    return "unknown", u


def handle(message):
    chat_id = message["chat"]["id"]
    text = (message.get("text") or "").strip()

    if text.startswith("/start") or text.startswith("/help") or text in ("❓ Помощь", "🔍 Проверить"):
        send(
            chat_id,
            "👋 <b>Привет!</b>\n\n"
            "Пришли <b>юзернейм</b> (с @ или без) — проверю, занят он или свободен.\n\n"
            "<i>Например: <code>@durov</code> или <code>spectral_test_123</code></i>",
            reply_markup=MENU,
        )
        return

    if text.startswith("/"):
        send(chat_id, "Пришли юзернейм для проверки.")
        return

    send(chat_id, f"🔎 <i>Проверяю @{text.lstrip('@')}...</i>")
    status, u = check_username(text)

    if status == "taken":
        send(chat_id, f"❌ <b>@{u} занят</b>\nКто-то уже владеет этим юзернеймом.")
    elif status == "free":
        send(chat_id, f"✅ <b>@{u} свободен</b>\nМожно регистрировать.")
    elif status == "invalid":
        send(chat_id, f"⚠️ <b>@{u} — некорректный</b>\n5–32 символа: a-z, 0-9, _.")
    elif status == "error":
        send(chat_id, "😔 Не удалось проверить (сеть). Попробуй ещё раз.")
    else:
        send(chat_id, f"🤔 <b>@{u}</b> — не смог определить точно.\nПроверь вручную: https://t.me/{u}")


def bot_loop():
    offset = None
    print("Username-checker запущен", flush=True)
    while True:
        try:
            for u in get_updates(offset):
                offset = u["update_id"] + 1
                if "message" in u:
                    handle(u["message"])
        except Exception as e:
            print("loop error:", e, flush=True)
            time.sleep(2)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/ok"):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"not found")

    def log_message(self, *args):
        pass


def main():
    if not TOKEN:
        print("Нет BOT_TOKEN")
        return

    threading.Thread(target=bot_loop, daemon=True).start()
    port = int(os.environ.get("PORT", "10000"))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
