import asyncio
import logging
import threading

from aiogram import Bot
from aiohttp import web

import partners

log = logging.getLogger("emoji")
DIR = partners.DATA / "emoji"
INDEX = DIR / "index.json"
_lock = threading.Lock()


def library() -> list[dict]:
    return partners.read(INDEX, [])


def ext(sticker) -> str:
    return ".tgs" if sticker.is_animated else ".webm" if sticker.is_video else ".webp"


async def store(bot: Bot, stickers, source: str) -> list[dict]:
    DIR.mkdir(parents=True, exist_ok=True)
    known = {e["id"] for e in library()}
    added = []
    for s in stickers:
        if not s.custom_emoji_id or s.custom_emoji_id in known:
            continue
        name = s.custom_emoji_id + ext(s)
        try:
            await bot.download(s.file_id, destination=DIR / name)
        except Exception:
            log.exception("Emoji not downloaded", extra={"emoji_id": s.custom_emoji_id})
            continue
        added.append({"id": s.custom_emoji_id, "emoji": s.emoji or "", "file": name, "source": source})
        known.add(s.custom_emoji_id)
    if added:
        with _lock:
            items = library()
            have = {e["id"] for e in items}
            items += [e for e in added if e["id"] not in have]
            partners.write(INDEX, items)
    return added


async def sync_topics(bot: Bot) -> None:
    try:
        added = await store(bot, await bot.get_forum_topic_icon_stickers(), "telegram")
        log.info("Emoji library synced", extra={"added": len(added), "total": len(library())})
    except Exception:
        log.exception("Emoji library sync failed")


async def add_custom(bot: Bot, ids: list[str]) -> list[dict]:
    return await store(bot, await bot.get_custom_emoji_stickers(custom_emoji_ids=ids[:200]), "admin")


async def list_emoji(request: web.Request) -> web.Response:
    items = sorted(library(), key=lambda e: e.get("source") != "admin")
    return web.json_response({"items": [{"id": e["id"], "emoji": e["emoji"], "file": "emoji/" + e["file"]} for e in items]},
                             headers={"Cache-Control": "no-store"})


def setup(app: web.Application) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    app.router.add_get("/api/emoji", list_emoji)
    app.router.add_static("/emoji", DIR, append_version=False)


def start_sync(bot: Bot) -> None:
    asyncio.get_running_loop().create_task(sync_topics(bot))
