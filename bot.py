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


def gen_variants(base: str):
    """Генерит похожие варианты ника."""
    variants = set()
    words = ["pro", "dev", "top", "real", "neo", "x", "tg", "bot", "ru", "me", "best", "official"]
    nums = ["1", "7", "77", "2025", "2026", "13", "99", "007", "24", "666"]

    # 1) числа в конец
    for n in nums:
        v = (base + n)[:32]
        if len(v) >= 5:
            variants.add(v)

    # 2) числа в начало
    for n in nums[:4]:
        v = (n + base)[:32]
        if len(v) >= 5:
            variants.add(v)

    # 3) слова в конец
    for w in words:
        v = (base + "_" + w)[:32]
        if len(v) >= 5:
            variants.add(v)

    # 4) слова в начало
    for w in words[:5]:
        v = (w + "_" + base)[:32]
        if len(v) >= 5:
            variants.add(v)

    # 5) с подчёркиванием + числа
    for n in nums[:5]:
        v = (base + "_" + n)[:32]
        if len(v) >= 5:
            variants.add(v)

    # 6) замена букв на цифры (leet)
    leet_map = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5", "t": "7"}
    leet = base
    for k, v in leet_map.items():
        leet = leet.replace(k, v)
    if leet != base:
        variants.add(leet[:32])
        variants.add((leet + "1")[:32])

    # 7) если base длиннее 20 — обрезаем и добавляем суффикс
    if len(base) > 20:
        variants.add((base[:20] + "_x")[:32])
        variants.add((base[:20] + "1")[:32])

    return [v for v in variants if re.fullmatch(r"[A-Za-z0-9_]{5,32}", v)]


def find_free_variants(base: str, need: int = 5):
    """Перебирает варианты и возвращает первые свободные."""
    variants = gen_variants(base)
    free = []
    for v in variants:
        status, _ = check_username(v)
        if status == "free":
            free.append(v)
        if len(free) >= need:
            break
    return free


def handle(message):
    chat_id = message["chat"]["id"]
    text = (message.get("text") or "").strip()

    if text.startswith("/start") or text.startswith("/help") or text in ("❓ Помощь", "🔍 Проверить"):
        send(
            chat_id,
            "👋 <b>Привет!</b>\n\n"
            "Пришли <b>юзернейм</b> (с @ или без) — проверю, занят он или свободен.\n"
            "Если занят — подберу несколько свободных похожих.\n\n"
            "<i>Например: <code>@durov</code></i>",
            reply_markup=MENU,
        )
        return

    if text.startswith("/"):
        send(chat_id, "Пришли юзернейм для проверки.")
        return

    send(chat_id, f"🔎 <i>Проверяю @{text.lstrip('@')}...</i>")
    status, u = check_username(text)

    if status == "free":
        send(chat_id, f"✅ <b>@{u} свободен</b>\nМожно регистрировать.")
        return

    if status == "invalid":
        send(chat_id, f"⚠️ <b>@{u} — некорректный</b>\n5–32 символа: a-z, 0-9, _.")
        return

    if status == "error":
        send(chat_id, "😔 Не удалось проверить (сеть). Попробуй ещё раз.")
        return

    if status == "taken":
        send(chat_id, f"❌ <b>@{u} занят</b>\nПодбираю похожие свободные варианты...")
        free = find_free_variants(u, need=5)
        if not free:
            send(chat_id, "😔 Не нашёл свободных похожих. Попробуй другое основание.")
            return
        lines = [f"✅ <b>Свободные варианты по «{u}»:</b>"]
        for v in free:
            lines.append(f"• <code>@{v}</code>")
        send(chat_id, "\n".join(lines), reply_markup=MENU)
        return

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
