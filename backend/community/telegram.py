import json
import logging
import threading
import urllib.request

from django.conf import settings

log = logging.getLogger("telegram")


def device_of(agent: str) -> str:
    if "iPhone" in agent or "iPad" in agent:
        return "iPhone/iPad"
    for key, name in (("Android", "Android"), ("Windows", "Windows"), ("Macintosh", "Mac"), ("Linux", "Linux")):
        if key in agent:
            return name
    return "браузер"


def call(method: str, payload: dict) -> dict | None:
    if not settings.BOT_TOKEN:
        return None
    req = urllib.request.Request(f"https://api.telegram.org/bot{settings.BOT_TOKEN}/{method}",
                                 data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read())
    except Exception:
        log.exception("Telegram call failed", extra={"method": method})
        return None


def login_notice(uid: int, sid: str, agent: str) -> None:
    payload = {
        "chat_id": uid,
        "text": f"✅ Вхід на сайт Auxilium виконано ({device_of(agent)}). Якщо це не ти — заверши сесію.",
        "reply_markup": {"inline_keyboard": [[{"text": "🚪 Завершити цю сесію", "callback_data": f"sess_end:{sid}"}]]},
    }
    threading.Thread(target=call, args=("sendMessage", payload), daemon=True).start()
