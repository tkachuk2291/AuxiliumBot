import logging

from aiogram import Bot
from asgiref.sync import sync_to_async
from django.conf import settings

from .models import Emoji

log = logging.getLogger("emoji")


def folder():
    path = settings.MEDIA_ROOT / "emoji"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ext(sticker) -> str:
    return ".tgs" if sticker.is_animated else ".webm" if sticker.is_video else ".webp"


@sync_to_async
def known_ids() -> set[str]:
    return set(Emoji.objects.values_list("id", flat=True))


@sync_to_async
def save(items: list[dict]) -> None:
    Emoji.objects.bulk_create([Emoji(**e) for e in items], ignore_conflicts=True)


@sync_to_async
def total() -> int:
    return Emoji.objects.count()


async def store(bot: Bot, stickers, source: str) -> list[dict]:
    known = await known_ids()
    added = []
    for s in stickers:
        if not s.custom_emoji_id or s.custom_emoji_id in known:
            continue
        name = s.custom_emoji_id + ext(s)
        try:
            await bot.download(s.file_id, destination=folder() / name)
        except Exception:
            log.exception("Emoji not downloaded", extra={"emoji_id": s.custom_emoji_id})
            continue
        added.append({"id": s.custom_emoji_id, "emoji": s.emoji or "", "file": name, "source": source})
        known.add(s.custom_emoji_id)
    if added:
        await save(added)
    return added


async def sync_topics(bot: Bot) -> None:
    try:
        added = await store(bot, await bot.get_forum_topic_icon_stickers(), "telegram")
        log.info("Emoji library synced", extra={"added": len(added), "total": await total()})
    except Exception:
        log.exception("Emoji library sync failed")


async def add_custom(bot: Bot, ids: list[str]) -> list[dict]:
    return await store(bot, await bot.get_custom_emoji_stickers(custom_emoji_ids=ids[:200]), "admin")
