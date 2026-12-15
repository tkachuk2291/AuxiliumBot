import asyncio
import re
import threading
import json
import logging
import os
import time
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand, BotCommandScopeAllChatAdministrators, BotCommandScopeAllPrivateChats, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, Message, WebAppInfo
from aiohttp import web

import emoji
import partners
import stats

log = logging.getLogger("auxbot")
APP_URL = os.getenv("WEBAPP_URL", "https://server.tail637fbe.ts.net:8443/auxilium/")
PORT = int(os.getenv("WEB_PORT", "8080"))
STATIC = Path(__file__).with_name("static")
RESERVED = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime"}
dp = Dispatcher()


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)), "level": record.levelname,
                "bot": "auxbot", "logger": record.name, "msg": record.getMessage()}
        data.update({k: v for k, v in vars(record).items() if k not in RESERVED})
        if "user_name" in data:
            data["name"] = data.pop("user_name")
        if record.exc_info:
            data["exc_type"] = record.exc_info[0].__name__
            data["exc_msg"] = str(record.exc_info[1])
            data["traceback"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False, default=str)


ME = {"username": "Auxilium_Helpers_bot", "main_app": False}
GROUP_CMD = re.compile(r"^/start[-_]help(@\w+)?(\s|$)", re.I)
PRIVATE = F.chat.type == "private"
WARNED: set[int] = set()
_menus_lock = threading.Lock()


def site_tab(url: str) -> str | None:
    if not url.startswith(APP_URL):
        return None
    from urllib.parse import parse_qs, urlparse
    return (parse_qs(urlparse(url).query).get("tab") or ["home"])[0]


def app_link(tab: str) -> str:
    return f"https://t.me/{ME['username']}?startapp={tab or 'home'}"


async def refresh_me(bot: Bot) -> None:
    try:
        me = await bot.get_me()
        ME.update(username=me.username, main_app=bool(getattr(me, "has_main_web_app", False)))
    except Exception:
        log.warning("getMe failed, keep cached profile")


def kb(admin: bool = False, icons: bool = True, group: bool = False) -> InlineKeyboardMarkup:
    conf = partners.settings()
    rows: list[list[InlineKeyboardButton]] = []
    for b in conf["buttons"]:
        if b["kind"] == "bot" and not group:
            continue
        if b["kind"] == "bot":
            btn = InlineKeyboardButton(text=b["text"], style=b.get("color") or None,
                                       icon_custom_emoji_id=(b.get("icon") or None) if icons else None,
                                       url=f"https://t.me/{ME['username']}")
        else:
            if b["kind"] == "tab":
                url = APP_URL + (f"?tab={b['value']}" if b["value"] else "")
            else:
                url = conf["group"] if b["kind"] == "group" else b["value"]
            tab = site_tab(url)
            look = dict(text=b["text"], style=b.get("color") or None, icon_custom_emoji_id=(b.get("icon") or None) if icons else None)
            if tab is not None and not group:
                btn = InlineKeyboardButton(**look, web_app=WebAppInfo(url=url))
            else:
                btn = InlineKeyboardButton(**look, url=app_link(tab) if tab is not None and ME["main_app"] else url)
        if b.get("same") and rows and len(rows[-1]) < 3:
            rows[-1].append(btn)
        else:
            rows.append([btn])
    if admin and not group:
        rows.append([InlineKeyboardButton(text="🔐 Вхід на сайт (для адмінів)", callback_data="admin_login")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


MENUS = partners.DATA / "menus.json"


def remember_menu(sent: Message) -> None:
    with _menus_lock:
        items = [m for m in partners.read(MENUS, []) if m["chat_id"] != sent.chat.id]
        items.append({"chat_id": sent.chat.id, "message_id": sent.message_id, "title": sent.chat.title or ""})
        partners.write(MENUS, items[-50:])


async def refresh_menus(bot: Bot) -> None:
    await refresh_me(bot)
    conf = partners.settings()
    gone = set()
    for m in partners.read(MENUS, []):
        for markup, html in ((kb(group=True), True), (kb(icons=False, group=True), True), (kb(icons=False, group=True), False)):
            try:
                await bot.edit_message_text(chat_id=m["chat_id"], message_id=m["message_id"], parse_mode="HTML" if html else None,
                                            text=conf["text"] if html else re.sub(r"<[^>]+>", "", conf["text"]), reply_markup=markup)
                log.info("Group menu refreshed", extra={"chat_id": m["chat_id"], "chat": m.get("title", "")})
                break
            except TelegramBadRequest as e:
                if "not modified" in str(e):
                    break
                if "not found" in str(e) or "can't be edited" in str(e):
                    log.info("Group menu gone, forgotten", extra={"chat_id": m["chat_id"], "error": str(e)})
                    gone.add((m["chat_id"], m["message_id"]))
                    break
                log.warning("Group menu refresh retry", extra={"chat_id": m["chat_id"], "error": str(e)})
            except Exception:
                log.exception("Group menu not refreshed", extra={"chat_id": m["chat_id"]})
                break
    if gone:
        with _menus_lock:
            partners.write(MENUS, [m for m in partners.read(MENUS, []) if (m["chat_id"], m["message_id"]) not in gone])


async def send_menu(message: Message, group: bool) -> None:
    user = message.from_user
    admin = user.id in partners.owners()
    conf = partners.settings()
    text, effect = conf["text"], (conf.get("effect") or None) if not group else None
    try:
        sent = await message.answer(text, reply_markup=kb(admin, group=group), parse_mode="HTML", message_effect_id=effect)
    except TelegramBadRequest as e:
        log.warning("Menu rejected, retry without icons and effect", extra={"user_id": user.id, "chat_id": message.chat.id, "error": str(e)})
        markup = kb(admin, icons=False, group=group)
        try:
            sent = await message.answer(text, reply_markup=markup, parse_mode="HTML")
        except TelegramBadRequest:
            sent = await message.answer(re.sub(r"<[^>]+>", "", text), reply_markup=markup)
    if group:
        old = [m for m in partners.read(MENUS, []) if m["chat_id"] == sent.chat.id]
        remember_menu(sent)
        for m in old:
            try:
                await message.bot.delete_message(m["chat_id"], m["message_id"])
            except Exception:
                log.info("Old group menu not deleted", extra={"chat_id": m["chat_id"]})


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.regexp(GROUP_CMD))
async def group_menu(message: Message) -> None:
    user = message.from_user
    allowed = user.id in partners.owners()
    log.info("Group menu requested", extra={"user_id": user.id, "user_name": user.full_name, "chat_id": message.chat.id,
                                            "chat": message.chat.title or "", "allowed": allowed})
    if not allowed:
        return
    await refresh_me(message.bot)
    old = message.reply_to_message
    if old and old.from_user and old.from_user.id == message.bot.id:
        for m in [x for x in partners.read(MENUS, []) if x["chat_id"] == message.chat.id and x["message_id"] != old.message_id]:
            try:
                await message.bot.delete_message(m["chat_id"], m["message_id"])
            except Exception:
                log.info("Old group menu not deleted", extra={"chat_id": m["chat_id"]})
        remember_menu(old)
        log.info("Group menu adopted", extra={"chat_id": message.chat.id, "message_id": old.message_id})
        await refresh_menus(message.bot)
    else:
        await send_menu(message, group=True)
    try:
        await message.delete()
    except Exception as e:
        log.info("Command message not deleted", extra={"chat_id": message.chat.id, "error": str(e)})
        if message.chat.id in WARNED:
            return
        WARNED.add(message.chat.id)
        try:
            await message.bot.send_message(user.id, f"⚠️ Меню в «{message.chat.title}» надіслано, але я не можу видалити команду /start-help.\n\n"
                                                    "Зроби мене адміном цієї групи з правом «Видаляти повідомлення» — і команда зникатиме сама.")
        except Exception:
            log.info("Admin not notified about delete rights", extra={"user_id": user.id})


@dp.message(CommandStart(), PRIVATE)
async def start(message: Message) -> None:
    user = message.from_user
    log.info("Start", extra={"user_id": user.id, "user_name": user.full_name, "username": user.username or ""})
    payload = (message.text or "").partition(" ")[2]
    try:
        await asyncio.to_thread(stats.bot_start, user.id, user.full_name, user.username or "", payload)
    except Exception:
        log.exception("Stat not saved")
    await send_menu(message, group=False)
    if payload in ("authors", "services", "partners", "rules"):
        names = {"authors": "🎓 Автори", "services": "🤝 Співпраця", "partners": "💼 Партнери", "rules": "📜 Правила чату"}
        await message.answer(f"👇 Розділ «{names[payload]}»", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"Відкрити {names[payload]}", web_app=WebAppInfo(url=f"{APP_URL}?tab={payload}"))]]))


@dp.message(Command("admin"), PRIVATE)
async def admin_cmd(message: Message) -> None:
    await send_login(message.from_user, message)


@dp.callback_query(F.data == "admin_login")
async def admin_login(call: CallbackQuery) -> None:
    await call.answer()
    await send_login(call.from_user, call.message)


async def send_login(user, target: Message) -> None:
    code = await asyncio.to_thread(partners.create_login, user.id, user.full_name, user.username or "")
    if not code:
        log.warning("Site login denied", extra={"user_id": user.id, "user_name": user.full_name, "username": user.username or ""})
        await target.answer("⛔️ Вхід на сайт лише для адмінів Auxilium.")
        return
    url = f"{APP_URL}?login={code}"
    await target.answer(
        "🔐 <b>Вхід на сайт Auxilium як адмін</b>\n\nВідкрий посилання на комп'ютері (у Telegram Desktop — просто натисни кнопку, "
        f"або скопіюй):\n<code>{url}</code>\n\nПосилання одноразове й діє 15 хвилин. Сесія в браузері — 30 днів. "
        "Нікому його не пересилай.",
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🖥 Відкрити сайт як адмін", url=url)]]))


async def login_notice(bot: Bot, uid: int, sid: str, agent: str) -> None:
    device = ("iPhone/iPad" if "iPhone" in agent or "iPad" in agent else "Android" if "Android" in agent else
              "Windows" if "Windows" in agent else "Mac" if "Macintosh" in agent else "Linux" if "Linux" in agent else "браузер")
    await bot.send_message(uid, f"✅ Вхід на сайт Auxilium виконано ({device}). Якщо це не ти — заверши сесію.",
                           reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
                               InlineKeyboardButton(text="🚪 Завершити цю сесію", callback_data=f"sess_end:{sid}")]]))


@dp.callback_query(F.data.startswith("sess_end:"))
async def end_session(call: CallbackQuery) -> None:
    found = await asyncio.to_thread(partners.revoke_session, call.data.split(":", 1)[1], call.from_user.id)
    await call.answer("Сесію завершено" if found else "Сесія вже неактивна")
    try:
        await call.message.edit_text("🚪 Сесію на сайті завершено." if found else "Сесія вже неактивна.")
    except Exception:
        log.warning("Session message not edited")


@dp.message(lambda m: m.chat.type == "private" and any(e.type == "custom_emoji" for e in (m.entities or [])))
async def add_emoji(message: Message) -> None:
    ids = [e.custom_emoji_id for e in message.entities if e.type == "custom_emoji"]
    if message.from_user.id not in partners.owners():
        return await search(message)
    added = await emoji.add_custom(message.bot, ids)
    log.info("Emoji added by admin", extra={"user_id": message.from_user.id, "count": len(added)})
    await message.answer(f"✨ Додано в бібліотеку анімацій: {len(added)}. Обирай їх у «🤖 Меню бота» → кнопка → «✨»."
                         if added else "Ці емодзі вже є в бібліотеці ✨")


@dp.message(PRIVATE, F.text & ~F.text.startswith("/"))
async def search(message: Message) -> None:
    from urllib.parse import quote
    q = message.text.strip()[:80]
    log.info("Search from chat", extra={"user_id": message.from_user.id, "query": q})
    await message.answer(f"🔎 Шукаю «{q}» у каталозі авторів:",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                             text="Показати результати", web_app=WebAppInfo(url=f"{APP_URL}?tab=authors&q={quote(q)}"))]]))


async def index(request: web.Request) -> web.Response:
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


def build_web() -> web.Application:
    app = web.Application(client_max_size=10 * 1024 * 1024)
    app.router.add_get("/", index)
    partners.setup(app)
    emoji.setup(app)
    stats.setup(app)
    app.router.add_static("/", STATIC, append_version=False)
    return app


async def main() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    runner = web.AppRunner(build_web(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Site listening", extra={"port": PORT})
    bot = Bot(os.environ["BOT_TOKEN"], session=AiohttpSession(timeout=15))
    partners.ON_LOGIN = lambda uid, sid, agent: login_notice(bot, uid, sid, agent)
    partners.ON_SETTINGS = lambda: refresh_menus(bot)
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Auxilium", web_app=WebAppInfo(url=APP_URL)))
    except Exception:
        log.exception("Menu button not set")
    try:
        me = await bot.get_me()
        ME.update(username=me.username, main_app=bool(getattr(me, "has_main_web_app", False)))
        log.info("Bot profile", extra={"username": me.username, "main_app": ME["main_app"]})
        await bot.set_my_commands([BotCommand(command="start", description="Меню Auxilium")], scope=BotCommandScopeAllPrivateChats())
        await bot.delete_my_commands(scope=BotCommandScopeAllChatAdministrators())
    except Exception:
        log.exception("Commands not set")
    emoji.start_sync(bot)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
