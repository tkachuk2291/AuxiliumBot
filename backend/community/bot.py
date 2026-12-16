import asyncio
import logging
import re
from urllib.parse import parse_qs, quote, urlparse

from aiogram import Bot, Dispatcher, F
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.types import (BotCommand, BotCommandScopeAllChatAdministrators, BotCommandScopeAllPrivateChats, CallbackQuery,
                           InlineKeyboardButton, InlineKeyboardMarkup, MenuButtonWebApp, Message, WebAppInfo)
from asgiref.sync import sync_to_async
from django.conf import settings

from . import emoji_lib, services, stats
from .models import GroupMenu, SiteSettings

log = logging.getLogger("auxbot")
dp = Dispatcher()
ME = {"username": "Auxilium_Helpers_bot", "main_app": False}
GROUP_CMD = re.compile(r"^/start[-_]help(@\w+)?(\s|$)", re.I)
PRIVATE = F.chat.type == "private"
WARNED: set[int] = set()
TAB_NAMES = {"authors": "🎓 Автори", "services": "🤝 Співпраця", "partners": "💼 Партнери", "rules": "📜 Правила чату"}

owners = sync_to_async(services.owners)
site_settings = sync_to_async(services.site_settings)


def app_url() -> str:
    return settings.WEBAPP_URL


def site_tab(url: str) -> str | None:
    if not url.startswith(app_url()):
        return None
    return (parse_qs(urlparse(url).query).get("tab") or ["home"])[0]


def app_link(tab: str) -> str:
    return f"https://t.me/{ME['username']}?startapp={tab or 'home'}"


async def refresh_me(bot: Bot) -> None:
    try:
        me = await bot.get_me()
        ME.update(username=me.username, main_app=bool(getattr(me, "has_main_web_app", False)))
    except Exception:
        log.warning("getMe failed, keep cached profile")


def kb(conf: dict, admin: bool = False, icons: bool = True, group: bool = False) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for b in conf["buttons"]:
        if b["kind"] == "bot" and not group:
            continue
        look = dict(text=b["text"], style=b.get("color") or None, icon_custom_emoji_id=(b.get("icon") or None) if icons else None)
        if b["kind"] == "bot":
            btn = InlineKeyboardButton(**look, url=f"https://t.me/{ME['username']}")
        else:
            if b["kind"] == "tab":
                url = app_url() + (f"?tab={b['value']}" if b["value"] else "")
            else:
                url = conf["group"] if b["kind"] == "group" else b["value"]
            tab = site_tab(url)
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


@sync_to_async
def menus() -> list[GroupMenu]:
    return list(GroupMenu.objects.all())


@sync_to_async
def menus_in(chat_id: int) -> list[GroupMenu]:
    return list(GroupMenu.objects.filter(chat_id=chat_id))


@sync_to_async
def remember_menu(chat_id: int, message_id: int, title: str) -> None:
    GroupMenu.objects.update_or_create(chat_id=chat_id, defaults={"message_id": message_id, "title": title})
    stale = GroupMenu.objects.order_by("-id").values_list("id", flat=True)[50:]
    GroupMenu.objects.filter(id__in=list(stale)).delete()


@sync_to_async
def forget_menus(pairs: set[tuple[int, int]]) -> None:
    for chat_id, message_id in pairs:
        GroupMenu.objects.filter(chat_id=chat_id, message_id=message_id).delete()


async def refresh_menus(bot: Bot) -> None:
    await refresh_me(bot)
    conf = await site_settings()
    gone = set()
    for m in await menus():
        variants = ((kb(conf, group=True), True), (kb(conf, icons=False, group=True), True), (kb(conf, icons=False, group=True), False))
        for markup, html in variants:
            try:
                await bot.edit_message_text(chat_id=m.chat_id, message_id=m.message_id, parse_mode="HTML" if html else None,
                                            text=conf["text"] if html else re.sub(r"<[^>]+>", "", conf["text"]), reply_markup=markup)
                log.info("Group menu refreshed", extra={"chat_id": m.chat_id, "chat": m.title})
                break
            except TelegramBadRequest as e:
                if "not modified" in str(e):
                    break
                if "not found" in str(e) or "can't be edited" in str(e):
                    log.info("Group menu gone, forgotten", extra={"chat_id": m.chat_id, "error": str(e)})
                    gone.add((m.chat_id, m.message_id))
                    break
                log.warning("Group menu refresh retry", extra={"chat_id": m.chat_id, "error": str(e)})
            except Exception:
                log.exception("Group menu not refreshed", extra={"chat_id": m.chat_id})
                break
    if gone:
        await forget_menus(gone)


async def send_menu(message: Message, group: bool) -> None:
    user = message.from_user
    admin = user.id in await owners()
    conf = await site_settings()
    text, effect = conf["text"], (conf.get("effect") or None) if not group else None
    try:
        sent = await message.answer(text, reply_markup=kb(conf, admin, group=group), parse_mode="HTML", message_effect_id=effect)
    except TelegramBadRequest as e:
        log.warning("Menu rejected, retry without icons and effect", extra={"user_id": user.id, "chat_id": message.chat.id, "error": str(e)})
        markup = kb(conf, admin, icons=False, group=group)
        try:
            sent = await message.answer(text, reply_markup=markup, parse_mode="HTML")
        except TelegramBadRequest:
            sent = await message.answer(re.sub(r"<[^>]+>", "", text), reply_markup=markup)
    if group:
        old = await menus_in(sent.chat.id)
        await remember_menu(sent.chat.id, sent.message_id, sent.chat.title or "")
        for m in old:
            try:
                await message.bot.delete_message(m.chat_id, m.message_id)
            except Exception:
                log.info("Old group menu not deleted", extra={"chat_id": m.chat_id})


@dp.message(F.chat.type.in_({"group", "supergroup"}), F.text.regexp(GROUP_CMD))
async def group_menu(message: Message) -> None:
    user = message.from_user
    allowed = user.id in await owners()
    log.info("Group menu requested", extra={"user_id": user.id, "user_name": user.full_name, "chat_id": message.chat.id,
                                            "chat": message.chat.title or "", "allowed": allowed})
    if not allowed:
        return
    await refresh_me(message.bot)
    old = message.reply_to_message
    if old and old.from_user and old.from_user.id == message.bot.id:
        for m in [x for x in await menus_in(message.chat.id) if x.message_id != old.message_id]:
            try:
                await message.bot.delete_message(m.chat_id, m.message_id)
            except Exception:
                log.info("Old group menu not deleted", extra={"chat_id": m.chat_id})
        await remember_menu(old.chat.id, old.message_id, old.chat.title or "")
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
        await sync_to_async(stats.bot_start)(user.id, user.full_name, user.username or "", payload)
    except Exception:
        log.exception("Stat not saved")
    await send_menu(message, group=False)
    if payload in TAB_NAMES:
        await message.answer(f"👇 Розділ «{TAB_NAMES[payload]}»", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"Відкрити {TAB_NAMES[payload]}", web_app=WebAppInfo(url=f"{app_url()}?tab={payload}"))]]))


@dp.message(Command("admin"), PRIVATE)
async def admin_cmd(message: Message) -> None:
    await send_login(message.from_user, message)


@dp.callback_query(F.data == "admin_login")
async def admin_login(call: CallbackQuery) -> None:
    await call.answer()
    await send_login(call.from_user, call.message)


async def send_login(user, target: Message) -> None:
    code = await sync_to_async(services.create_login)(user.id, user.full_name, user.username or "")
    if not code:
        log.warning("Site login denied", extra={"user_id": user.id, "user_name": user.full_name, "username": user.username or ""})
        await target.answer("⛔️ Вхід на сайт лише для адмінів Auxilium.")
        return
    url = f"{app_url()}?login={code}"
    await target.answer(
        "🔐 <b>Вхід на сайт Auxilium як адмін</b>\n\nВідкрий посилання на комп'ютері (у Telegram Desktop — просто натисни кнопку, "
        f"або скопіюй):\n<code>{url}</code>\n\nПосилання одноразове й діє 15 хвилин. Сесія в браузері — 30 днів. "
        "Нікому його не пересилай.",
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🖥 Відкрити сайт як адмін", url=url)]]))


@dp.callback_query(F.data.startswith("sess_end:"))
async def end_session(call: CallbackQuery) -> None:
    found = await sync_to_async(services.revoke_session)(call.data.split(":", 1)[1], call.from_user.id)
    await call.answer("Сесію завершено" if found else "Сесія вже неактивна")
    try:
        await call.message.edit_text("🚪 Сесію на сайті завершено." if found else "Сесія вже неактивна.")
    except Exception:
        log.warning("Session message not edited")


@dp.message(lambda m: m.chat.type == "private" and any(e.type == "custom_emoji" for e in (m.entities or [])))
async def add_emoji(message: Message) -> None:
    ids = [e.custom_emoji_id for e in message.entities if e.type == "custom_emoji"]
    if message.from_user.id not in await owners():
        return await search(message)
    added = await emoji_lib.add_custom(message.bot, ids)
    log.info("Emoji added by admin", extra={"user_id": message.from_user.id, "count": len(added)})
    await message.answer(f"✨ Додано в бібліотеку анімацій: {len(added)}. Обирай їх у «🤖 Меню бота» → кнопка → «✨»."
                         if added else "Ці емодзі вже є в бібліотеці ✨")


@dp.message(PRIVATE, F.text & ~F.text.startswith("/"))
async def search(message: Message) -> None:
    q = message.text.strip()[:80]
    log.info("Search from chat", extra={"user_id": message.from_user.id, "query": q})
    await message.answer(f"🔎 Шукаю «{q}» у каталозі авторів:",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
                             text="Показати результати", web_app=WebAppInfo(url=f"{app_url()}?tab=authors&q={quote(q)}"))]]))


@sync_to_async
def menu_version() -> int:
    return SiteSettings.load().menu_version


async def watch_menu(bot: Bot) -> None:
    seen = await menu_version()
    while True:
        await asyncio.sleep(3)
        try:
            current = await menu_version()
            if current != seen:
                seen = current
                log.info("Menu settings changed, refreshing group menus", extra={"version": current})
                await refresh_menus(bot)
        except Exception:
            log.exception("Menu watch failed")


async def run() -> None:
    bot = Bot(settings.BOT_TOKEN, session=AiohttpSession(timeout=15))
    try:
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="Auxilium", web_app=WebAppInfo(url=app_url())))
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
    tasks = [asyncio.create_task(emoji_lib.sync_topics(bot)), asyncio.create_task(watch_menu(bot))]
    try:
        await dp.start_polling(bot)
    finally:
        for t in tasks:
            t.cancel()
