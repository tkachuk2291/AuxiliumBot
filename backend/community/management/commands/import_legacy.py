import json
import shutil
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from community import services
from community.models import AdminSession, Author, Emoji, Event, GroupMenu, Partner, SiteSettings


def read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


class Command(BaseCommand):
    help = "Import data of the old aiohttp AuxiliumBot (JSON files, stats.db, uploads, emoji) into the Django database."

    def add_arguments(self, parser):
        parser.add_argument("source", help="Old data directory (authors.json, partners.json, settings.json, stats.db …)")
        parser.add_argument("--replace", action="store_true", help="Wipe current content before importing")

    def handle(self, source, replace, **options):
        src = Path(source)
        if not src.is_dir():
            raise CommandError(f"{src} is not a directory")
        media = Path(settings.MEDIA_ROOT)
        with transaction.atomic():
            if replace:
                for model in (Author, Partner, AdminSession, Event, GroupMenu, Emoji, SiteSettings):
                    model.objects.all().delete()
            authors = [a for a in (services.clean_author(x) for x in read(src / "authors.json", []) or []) if a]
            Author.objects.bulk_create([Author(order=i, **a) for i, a in enumerate(authors)])
            partners = read(src / "partners.json", [])
            Partner.objects.bulk_create([Partner(id=p["id"], order=i, template=p.get("template", ""), blocks=p.get("blocks", []),
                                                 updated=int(p.get("updated", 0))) for i, p in enumerate(partners)])
            raw = read(src / "settings.json", {})
            SiteSettings.objects.update_or_create(pk=1, defaults={
                "group": raw.get("group", ""), "packages": raw.get("packages"), "text": raw.get("text", ""),
                "buttons": raw.get("buttons"), "effect": raw.get("effect")})
            sessions = read(src / "sessions.json", {})
            AdminSession.objects.bulk_create([AdminSession(token=t, sid=s.get("sid", ""), uid=s["uid"], name=s.get("name", ""),
                                                           username=s.get("username", ""), created=s.get("created", 0),
                                                           expires=s.get("expires", 0), agent=s.get("agent", ""))
                                              for t, s in sessions.items()])
            GroupMenu.objects.bulk_create([GroupMenu(chat_id=m["chat_id"], message_id=m["message_id"], title=m.get("title", ""))
                                           for m in read(src / "menus.json", [])], ignore_conflicts=True)
            emoji = read(src / "emoji" / "index.json", [])
            Emoji.objects.bulk_create([Emoji(id=e["id"], emoji=e.get("emoji", ""), file=e["file"], source=e.get("source", "telegram"))
                                       for e in emoji], ignore_conflicts=True)
            events = 0
            if (src / "stats.db").exists():
                db = sqlite3.connect(src / "stats.db")
                rows = db.execute("select ts, vid, sid, uid, uname, src, event, target, extra, admin from events order by rowid").fetchall()
                db.close()
                fields = ("ts", "vid", "sid", "uid", "uname", "src", "event", "target", "extra", "admin")
                Event.objects.bulk_create([Event(**{k: ("" if v is None and k not in ("uid",) else v) for k, v in zip(fields, r)}) for r in rows],
                                          batch_size=2000)
                events = len(rows)
        for folder in ("uploads", "emoji"):
            if (src / folder).is_dir():
                shutil.copytree(src / folder, media / folder, dirs_exist_ok=True)
        self.stdout.write(self.style.SUCCESS(
            f"Imported: {len(authors)} authors, {len(partners)} partners, {len(sessions)} sessions, {len(emoji)} emoji, {events} events"))
