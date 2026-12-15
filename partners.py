import asyncio
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qsl

from aiohttp import web

log = logging.getLogger("partners")
DATA = Path(os.getenv("DATA_DIR", "/app/data"))
FILE = DATA / "partners.json"
AUTHORS = DATA / "authors.json"
SETTINGS = DATA / "settings.json"
GROUP = "https://t.me/auxik_doc19"
DEFAULT_TEXT = ("✦ <b>Auxilium</b> — спільнота взаємодопомоги\n<i>Si felix esse vis, esto</i>\n\n"
                "Перевірені автори курсових, дипломних, рефератів, вищої математики, права, економіки, мов та IT. "
                "Відкривай каталог, шукай за предметом чи ніком і пиши автору напряму 👇")
DEFAULT_BUTTONS = [
    {"text": "✦ Відкрити Auxilium", "kind": "url", "value": "https://server.tail637fbe.ts.net:8443/auxilium/", "same": False, "color": "primary"},
    {"text": "🎓 Автори", "kind": "tab", "value": "authors", "same": False},
    {"text": "🤝 Співпраця", "kind": "tab", "value": "services", "same": True},
    {"text": "💼 Партнери", "kind": "tab", "value": "partners", "same": False},
    {"text": "📜 Правила чату", "kind": "tab", "value": "rules", "same": True},
    {"text": "🤖 Бот Auxilium", "kind": "bot", "value": "", "same": False, "color": "success"},
]
TABS = ("", "authors", "services", "partners", "rules")
COLORS = ("", "primary", "success", "danger")
EFFECTS = ("", "5104841245755180586", "5046509860389126442", "5159385139981059251", "5107584321108051014")
DEFAULT_PACKAGES = [
    {"id": "year", "title": "Абонемент на рік", "months": 12, "price": 8500, "old": 12000, "promo": "Акція", "until": "", "hit": True},
    {"id": "half", "title": "Абонемент на пів року", "months": 6, "price": 6000, "old": 8000, "promo": "Акція", "until": "", "hit": False},
]
UPLOADS = DATA / "uploads"
MAX_IMAGE = 8 * 1024 * 1024
IMAGE_TYPES = {b"\xff\xd8\xff": ".jpg", b"\x89PNG": ".png", b"RIFF": ".webp", b"GIF8": ".gif"}
BLOCK_TYPES = ("title", "image", "text", "list", "price", "button", "tags", "ad")
_lock = threading.Lock()


ACCESS_FILE = Path(os.getenv("ACCESS_FILE", "/access/AuxiliumBot.json"))


def owners() -> set[int]:
    ids = {int(x) for x in os.getenv("ALLOWED_IDS", "").replace(" ", "").split(",") if x.isdigit()}
    return ids | {int(x) for x in read(ACCESS_FILE, {}).get("allowed", []) if str(x).isdigit()}


def check_init(raw: str) -> dict | None:
    token = os.getenv("BOT_TOKEN", "")
    if not raw or not token:
        return None
    pairs = dict(parse_qsl(raw, keep_blank_values=True))
    got = pairs.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), got):
        return None
    if time.time() - int(pairs.get("auth_date", "0") or 0) > 7 * 86400:
        return None
    try:
        return json.loads(pairs.get("user", "{}"))
    except ValueError:
        return None


SESSIONS = DATA / "sessions.json"
SESSION_DAYS = 30
LOGIN_TTL = 900
LOGINS: dict[str, dict] = {}


def session_user(token: str) -> dict | None:
    if not token:
        return None
    s = read(SESSIONS, {}).get(token)
    if not s or s.get("expires", 0) < time.time():
        return None
    return {"id": s["uid"], "first_name": s.get("name", ""), "username": s.get("username", ""), "session": s.get("sid")}


def request_user(request: web.Request) -> dict | None:
    return check_init(request.headers.get("X-Init-Data", "")) or session_user(request.headers.get("X-Session", ""))


def is_owner(request: web.Request) -> dict | None:
    user = request_user(request)
    return user if user and user.get("id") in owners() else None


def create_login(uid: int, name: str, username: str) -> str | None:
    if uid not in owners():
        return None
    now = time.time()
    for code in [c for c, e in LOGINS.items() if now - e["at"] > LOGIN_TTL]:
        LOGINS.pop(code, None)
    code = secrets.token_urlsafe(24)
    LOGINS[code] = {"at": now, "uid": uid, "name": name, "username": username}
    log.info("Site login link issued", extra={"user_id": uid})
    return code


ON_LOGIN = None
ON_SETTINGS = None


def revoke_session(sid: str, uid: int) -> bool:
    with _lock:
        sessions = read(SESSIONS, {})
        keep = {k: v for k, v in sessions.items() if not (v.get("sid") == sid and v.get("uid") == uid)}
        write(SESSIONS, keep)
    found = len(keep) != len(sessions)
    log.info("Site session revoked", extra={"user_id": uid, "session": sid, "found": found})
    return found


async def login_redeem(request: web.Request) -> web.Response:
    body = await request.json()
    entry = LOGINS.pop(str(body.get("code", "")), None)
    if not entry or time.time() - entry["at"] > LOGIN_TTL:
        return web.json_response({"error": "Посилання для входу застаріло або вже використане. Візьми нове в боті."}, status=400)
    if entry["uid"] not in owners():
        return web.json_response({"error": "Ти більше не адмін Auxilium."}, status=403)
    token, sid, now = secrets.token_urlsafe(32), secrets.token_hex(6), time.time()
    agent = request.headers.get("User-Agent", "")[:200]
    with _lock:
        sessions = {k: v for k, v in read(SESSIONS, {}).items() if v.get("expires", 0) > now}
        sessions[token] = {"uid": entry["uid"], "name": entry["name"], "username": entry["username"], "sid": sid,
                           "created": int(now), "expires": int(now + SESSION_DAYS * 86400), "agent": agent}
        write(SESSIONS, sessions)
    log.info("Site login confirmed", extra={"user_id": entry["uid"], "session": sid})
    if ON_LOGIN:
        try:
            await ON_LOGIN(entry["uid"], sid, agent)
        except Exception:
            log.exception("Login notice not sent")
    return web.json_response({"token": token, "name": entry["name"]})


async def logout(request: web.Request) -> web.Response:
    token = request.headers.get("X-Session", "")
    with _lock:
        sessions = read(SESSIONS, {})
        if sessions.pop(token, None):
            write(SESSIONS, sessions)
    return web.json_response({"ok": True})


def read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write(path: Path, value) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(path)


def load() -> list[dict]:
    return read(FILE, [])


def link(value: str) -> str:
    value = value.strip()[:500]
    if value.startswith("@"):
        value = "https://t.me/" + value[1:]
    return value if value.startswith(("https://", "http://", "tg://")) else ""


def clean_value(kind: str, value):
    if kind == "button":
        value = value if isinstance(value, dict) else {}
        return {"text": str(value.get("text", "")).strip()[:40], "link": link(str(value.get("link", "")))}
    if kind == "ad":
        return bool(value)
    if kind == "tags":
        parts = value if isinstance(value, list) else str(value or "").split(",")
        return [str(t).strip()[:30] for t in parts if str(t).strip()][:15]
    if kind == "image":
        value = str(value or "").strip()[:300]
        return value if value.startswith(("uploads/", "img/")) else ""
    limit = {"title": 120, "price": 120}.get(kind, 6000)
    return str(value or "").strip()[:limit]


def clean_partner(body: dict, old: dict | None) -> dict:
    blocks = []
    for b in (body.get("blocks") or [])[:30]:
        kind = str(b.get("type", ""))
        if kind in BLOCK_TYPES:
            blocks.append({"type": kind, "label": str(b.get("label", "")).strip()[:60] or kind,
                           "value": clean_value(kind, b.get("value"))})
    return {"id": (old or {}).get("id") or uuid.uuid4().hex[:10], "template": str(body.get("template", ""))[:40],
            "blocks": blocks, "updated": int(time.time())}


def title_of(item: dict) -> str:
    return next((b["value"] for b in item.get("blocks", []) if b["type"] == "title" and b["value"]), "")


def words(value, limit: int, size: int) -> list[str]:
    parts = value if isinstance(value, list) else str(value or "").split(",")
    return [str(t).strip()[:size] for t in parts if str(t).strip()][:limit]


def clean_author(a: dict) -> dict | None:
    handle = str(a.get("handle", "")).strip().lstrip("@")[:40]
    name = str(a.get("name", "")).strip()[:80]
    if not name or not handle.replace("_", "").isalnum():
        return None
    img = str(a.get("img", "") or "").strip()[:300]
    sections = [{"title": str(x.get("title", "")).strip()[:120], "text": str(x.get("text", "")).strip()[:3000]}
                for x in (a.get("sections") or [])[:12] if isinstance(x, dict) and (x.get("title") or x.get("text"))]
    return {"handle": handle, "name": name, "img": img if img.startswith(("uploads/", "img/")) else "",
            "headline": str(a.get("headline", "")).strip()[:300],
            "about": [str(p).strip()[:3000] for p in (a.get("about") or [])[:30] if str(p).strip()],
            "sections": sections, "tags": words(a.get("tags"), 40, 40), "badges": words(a.get("badges"), 8, 40)}


async def list_authors(request: web.Request) -> web.Response:
    return web.json_response({"items": read(AUTHORS, None)}, headers={"Cache-Control": "no-store"})


async def save_authors(request: web.Request) -> web.Response:
    user = is_owner(request)
    if not user:
        return forbidden()
    body = await request.json()
    raw = body.get("items")
    if not isinstance(raw, list) or len(raw) > 300:
        return web.json_response({"error": "Невірні дані"}, status=400)
    items = []
    for a in raw:
        item = clean_author(a if isinstance(a, dict) else {})
        if item is None:
            label = a.get("name", "") if isinstance(a, dict) else ""
            return web.json_response({"error": f"Перевір ім'я та нік автора «{label}»"}, status=400)
        items.append(item)
    with _lock:
        write(AUTHORS, items)
    log.info("Authors saved", extra={"user_id": user["id"], "count": len(items), "action": str(body.get("action", ""))[:40]})
    return web.json_response({"items": items})


def settings() -> dict:
    data = read(SETTINGS, {})
    return {"group": data.get("group") or GROUP,
            "packages": data["packages"] if isinstance(data.get("packages"), list) else DEFAULT_PACKAGES,
            "text": data.get("text") or DEFAULT_TEXT,
            "buttons": data["buttons"] if isinstance(data.get("buttons"), list) else DEFAULT_BUTTONS,
            "effect": data.get("effect", EFFECTS[1])}


def clean_button(b: dict) -> dict | None:
    text = str(b.get("text", "")).strip()[:64]
    kind = b.get("kind") if b.get("kind") in ("tab", "url", "group", "bot") else "tab"
    value = str(b.get("value", "") or "").strip()
    if kind == "tab" and value not in TABS:
        value = ""
    if kind == "url":
        value = link(value)
    if kind in ("group", "bot"):
        value = ""
    if not text or (kind == "url" and not value):
        return None
    color = b.get("color") if b.get("color") in COLORS else ""
    icon = str(b.get("icon", "") or "").strip()
    return {"text": text, "kind": kind, "value": value, "same": bool(b.get("same")), "color": color,
            "icon": icon if icon.isdigit() and len(icon) <= 32 else ""}


def num(value, top: int) -> int:
    try:
        return max(0, min(top, int(float(str(value).replace(" ", "").replace(",", ".")))))
    except ValueError:
        return 0


def clean_package(p: dict) -> dict | None:
    title = str(p.get("title", "")).strip()[:80]
    price = num(p.get("price"), 10_000_000)
    if not title or not price:
        return None
    old = num(p.get("old"), 10_000_000)
    until = str(p.get("until", "") or "").strip()[:10]
    return {"id": str(p.get("id") or uuid.uuid4().hex[:8])[:20], "title": title, "months": num(p.get("months"), 120) or 12,
            "price": price, "old": old if old > price else 0, "promo": str(p.get("promo", "")).strip()[:60],
            "until": until if len(until) == 10 and until[4] == "-" and until[7] == "-" else "",
            "hit": bool(p.get("hit")), "note": str(p.get("note", "")).strip()[:200]}


async def get_settings(request: web.Request) -> web.Response:
    return web.json_response(dict(settings(), defText=DEFAULT_TEXT, defButtons=DEFAULT_BUTTONS), headers={"Cache-Control": "no-store"})


async def save_settings(request: web.Request) -> web.Response:
    user = is_owner(request)
    if not user:
        return forbidden()
    body = await request.json()
    with _lock:
        data = settings()
        if "group" in body:
            group = link(str(body.get("group") or ""))
            if not group:
                return web.json_response({"error": "Посилання має бути https://t.me/... або @нік"}, status=400)
            data["group"] = group
        if "text" in body:
            text = str(body.get("text") or "").strip()[:3500]
            if not text:
                return web.json_response({"error": "Текст привітання не може бути порожнім"}, status=400)
            data["text"] = text
        if "effect" in body:
            data["effect"] = body["effect"] if body["effect"] in EFFECTS else ""
        if "buttons" in body:
            raw = body.get("buttons")
            if not isinstance(raw, list) or not raw or len(raw) > 30:
                return web.json_response({"error": "Має бути від 1 до 30 кнопок"}, status=400)
            items = []
            for b in raw:
                item = clean_button(b if isinstance(b, dict) else {})
                if item is None:
                    return web.json_response({"error": "У кожної кнопки має бути назва, а в посилання — https://… або @нік"}, status=400)
                items.append(item)
            items[0]["same"] = False
            data["buttons"] = items
        if "packages" in body:
            raw = body.get("packages")
            if not isinstance(raw, list) or len(raw) > 12:
                return web.json_response({"error": "Невірні дані"}, status=400)
            items = []
            for p in raw:
                item = clean_package(p if isinstance(p, dict) else {})
                if item is None:
                    return web.json_response({"error": "У кожного пакета мають бути назва і ціна"}, status=400)
                items.append(item)
            data["packages"] = items
        write(SETTINGS, data)
    log.info("Settings saved", extra={"user_id": user["id"], "group": data["group"], "packages": len(data["packages"]),
                                     "buttons": len(data["buttons"])})
    if ON_SETTINGS and ({"text", "buttons", "effect", "group"} & set(body)):
        asyncio.get_running_loop().create_task(ON_SETTINGS())
    return web.json_response(data)


def forbidden() -> web.Response:
    return web.json_response({"error": "forbidden"}, status=403)


async def me(request: web.Request) -> web.Response:
    raw = request.headers.get("X-Init-Data", "")
    user = request_user(request)
    owner = bool(user and user.get("id") in owners())
    log.info("Owner check", extra={"user_id": (user or {}).get("id"), "has_init": bool(raw),
                                   "has_session": bool(request.headers.get("X-Session")), "valid": bool(user), "owner": owner})
    return web.json_response({"owner": owner, "name": (user or {}).get("first_name", "") if owner else ""})


async def list_items(request: web.Request) -> web.Response:
    return web.json_response({"items": load()}, headers={"Cache-Control": "no-store"})


async def upsert(request: web.Request) -> web.Response:
    user = is_owner(request)
    if not user:
        return forbidden()
    body = await request.json()
    with _lock:
        items = load()
        pid = body.get("id")
        idx = next((i for i, x in enumerate(items) if x["id"] == pid), None)
        item = clean_partner(body, items[idx] if idx is not None else None)
        if not title_of(item):
            return web.json_response({"error": "Заповни назву партнера"}, status=400)
        if idx is None:
            items.append(item)
        else:
            items[idx] = item
        write(FILE, items)
    log.info("Partner saved", extra={"user_id": user["id"], "partner": item["id"], "title": title_of(item)})
    return web.json_response({"item": item})


async def delete(request: web.Request) -> web.Response:
    user = is_owner(request)
    if not user:
        return forbidden()
    pid = request.match_info["id"]
    with _lock:
        write(FILE, [x for x in load() if x["id"] != pid])
    log.info("Partner deleted", extra={"user_id": user["id"], "partner": pid})
    return web.json_response({"ok": True})


async def move(request: web.Request) -> web.Response:
    if not is_owner(request):
        return forbidden()
    body = await request.json()
    with _lock:
        items = load()
        idx = next((i for i, x in enumerate(items) if x["id"] == body.get("id")), None)
        step = -1 if body.get("dir") == "up" else 1
        if idx is not None and 0 <= idx + step < len(items):
            items[idx], items[idx + step] = items[idx + step], items[idx]
            write(FILE, items)
    return web.json_response({"ok": True})


async def upload(request: web.Request) -> web.Response:
    user = is_owner(request)
    if not user:
        return forbidden()
    reader = await request.multipart()
    part = await reader.next()
    if part is None:
        return web.json_response({"error": "Немає файлу"}, status=400)
    data = bytearray()
    while True:
        chunk = await part.read_chunk(256 * 1024)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > MAX_IMAGE:
            return web.json_response({"error": "Фото більше 8 МБ"}, status=413)
    ext = next((e for sig, e in IMAGE_TYPES.items() if bytes(data[:len(sig)]) == sig), None)
    if not ext:
        return web.json_response({"error": "Це не схоже на фото (jpg, png, webp, gif)"}, status=400)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex[:16] + ext
    (UPLOADS / name).write_bytes(bytes(data))
    log.info("Image uploaded", extra={"user_id": user["id"], "file": name, "size": len(data)})
    return web.json_response({"url": "uploads/" + name})


def setup(app: web.Application) -> None:
    UPLOADS.mkdir(parents=True, exist_ok=True)
    app.router.add_get("/api/partners/me", me)
    app.router.add_post("/api/login/redeem", login_redeem)
    app.router.add_post("/api/logout", logout)
    app.router.add_get("/api/settings", get_settings)
    app.router.add_post("/api/settings", save_settings)
    app.router.add_get("/api/authors", list_authors)
    app.router.add_post("/api/authors", save_authors)
    app.router.add_get("/api/partners", list_items)
    app.router.add_post("/api/partners", upsert)
    app.router.add_post("/api/partners/move", move)
    app.router.add_post("/api/partners/upload", upload)
    app.router.add_delete("/api/partners/{id}", delete)
    app.router.add_static("/uploads", UPLOADS, append_version=False)
