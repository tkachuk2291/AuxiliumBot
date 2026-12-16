import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid
from urllib.parse import parse_qsl

from django.conf import settings as conf
from django.db import transaction

from .models import AdminSession, LoginCode, SiteSettings

log = logging.getLogger("partners")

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
BLOCK_TYPES = ("title", "image", "text", "list", "price", "button", "tags", "ad")
SESSION_DAYS = 30
LOGIN_TTL = 900


class Invalid(ValueError):
    pass


def owners() -> set[int]:
    ids = {int(x) for x in conf.ALLOWED_IDS if x.isdigit()}
    try:
        access = json.loads(conf.ACCESS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        access = {}
    return ids | {int(x) for x in access.get("allowed", []) if str(x).isdigit()}


def check_init(raw: str) -> dict | None:
    token = conf.BOT_TOKEN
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


def session_user(token: str) -> dict | None:
    if not token:
        return None
    s = AdminSession.objects.filter(token=token, expires__gt=int(time.time())).first()
    if not s:
        return None
    return {"id": s.uid, "first_name": s.name, "username": s.username, "session": s.sid}


def create_login(uid: int, name: str, username: str) -> str | None:
    if uid not in owners():
        return None
    now = int(time.time())
    LoginCode.objects.filter(created__lt=now - LOGIN_TTL).delete()
    code = secrets.token_urlsafe(24)
    LoginCode.objects.create(code=code, uid=uid, name=name[:120], username=username[:64], created=now)
    log.info("Site login link issued", extra={"user_id": uid})
    return code


def redeem_login(code: str, agent: str) -> tuple[AdminSession, str]:
    now = int(time.time())
    with transaction.atomic():
        entry = LoginCode.objects.filter(code=code).first()
        if entry:
            entry.delete()
    if not entry or now - entry.created > LOGIN_TTL:
        raise Invalid("Посилання для входу застаріло або вже використане. Візьми нове в боті.")
    if entry.uid not in owners():
        raise PermissionError("Ти більше не адмін Auxilium.")
    AdminSession.objects.filter(expires__lte=now).delete()
    session = AdminSession.objects.create(
        token=secrets.token_urlsafe(32), sid=secrets.token_hex(6), uid=entry.uid, name=entry.name, username=entry.username,
        created=now, expires=now + SESSION_DAYS * 86400, agent=agent[:200])
    log.info("Site login confirmed", extra={"user_id": entry.uid, "session": session.sid})
    return session, entry.name


def revoke_session(sid: str, uid: int) -> bool:
    found, _ = AdminSession.objects.filter(sid=sid, uid=uid).delete()
    log.info("Site session revoked", extra={"user_id": uid, "session": sid, "found": bool(found)})
    return bool(found)


def link(value: str) -> str:
    value = value.strip()[:500]
    if value.startswith("@"):
        value = "https://t.me/" + value[1:]
    return value if value.startswith(("https://", "http://", "tg://")) else ""


def words(value, limit: int, size: int) -> list[str]:
    parts = value if isinstance(value, list) else str(value or "").split(",")
    return [str(t).strip()[:size] for t in parts if str(t).strip()][:limit]


def clean_value(kind: str, value):
    if kind == "button":
        value = value if isinstance(value, dict) else {}
        return {"text": str(value.get("text", "")).strip()[:40], "link": link(str(value.get("link", "")))}
    if kind == "ad":
        return bool(value)
    if kind == "tags":
        return words(value, 15, 30)
    if kind == "image":
        value = str(value or "").strip()[:300]
        return value if value.startswith(("uploads/", "img/")) else ""
    limit = {"title": 120, "price": 120}.get(kind, 6000)
    return str(value or "").strip()[:limit]


def clean_blocks(raw) -> list[dict]:
    blocks = []
    for b in (raw or [])[:30]:
        if not isinstance(b, dict):
            continue
        kind = str(b.get("type", ""))
        if kind in BLOCK_TYPES:
            blocks.append({"type": kind, "label": str(b.get("label", "")).strip()[:60] or kind, "value": clean_value(kind, b.get("value"))})
    return blocks


def title_of(blocks: list[dict]) -> str:
    return next((b["value"] for b in blocks if b["type"] == "title" and b["value"]), "")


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


def site_settings() -> dict:
    s = SiteSettings.load()
    return {"group": s.group or GROUP,
            "packages": s.packages if isinstance(s.packages, list) else DEFAULT_PACKAGES,
            "text": s.text or DEFAULT_TEXT,
            "buttons": s.buttons if isinstance(s.buttons, list) else DEFAULT_BUTTONS,
            "effect": s.effect if s.effect is not None else EFFECTS[1]}


def update_settings(body: dict) -> tuple[dict, bool]:
    with transaction.atomic():
        s = SiteSettings.objects.select_for_update().get_or_create(pk=1)[0]
        if "group" in body:
            group = link(str(body.get("group") or ""))
            if not group:
                raise Invalid("Посилання має бути https://t.me/... або @нік")
            s.group = group
        if "text" in body:
            text = str(body.get("text") or "").strip()[:3500]
            if not text:
                raise Invalid("Текст привітання не може бути порожнім")
            s.text = text
        if "effect" in body:
            s.effect = body["effect"] if body["effect"] in EFFECTS else ""
        if "buttons" in body:
            raw = body.get("buttons")
            if not isinstance(raw, list) or not raw or len(raw) > 30:
                raise Invalid("Має бути від 1 до 30 кнопок")
            items = [clean_button(b if isinstance(b, dict) else {}) for b in raw]
            if any(i is None for i in items):
                raise Invalid("У кожної кнопки має бути назва, а в посилання — https://… або @нік")
            items[0]["same"] = False
            s.buttons = items
        if "packages" in body:
            raw = body.get("packages")
            if not isinstance(raw, list) or len(raw) > 12:
                raise Invalid("Невірні дані")
            items = [clean_package(p if isinstance(p, dict) else {}) for p in raw]
            if any(i is None for i in items):
                raise Invalid("У кожного пакета мають бути назва і ціна")
            s.packages = items
        menu_changed = bool({"text", "buttons", "effect", "group"} & set(body))
        if menu_changed:
            s.menu_version += 1
        s.save()
    return site_settings(), menu_changed
