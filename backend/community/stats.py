import json
import time
from collections import defaultdict
from urllib.parse import urlparse

from django.db import connection

from . import services
from .models import Event

EVENTS = {"visit", "page", "search", "filter", "more", "write", "click", "partner", "leave", "bot_start"}


def clip(value, size: int = 200) -> str:
    return str(value if value is not None else "")[:size]


def bot_start(user_id: int, name: str, username: str, payload: str) -> None:
    who = f"{name} @{username}" if username else name
    Event.objects.create(ts=int(time.time()), vid=f"tg{user_id}", sid="", uid=user_id, uname=who[:80], src="bot",
                         event="bot_start", target=payload[:100], extra="", admin=int(user_id in services.owners()))


def record_batch(body: dict, user) -> int:
    uid = user.id if user else None
    uname = user.display if user else ""
    admin = int(bool(uid and uid in services.owners()))
    src = "miniapp" if body.get("src") == "miniapp" else "site"
    vid, sid, now = clip(body.get("vid"), 40), clip(body.get("sid"), 40), int(time.time())
    rows = []
    for e in (body.get("events") or [])[:25]:
        if not isinstance(e, dict) or e.get("event") not in EVENTS or e["event"] == "bot_start":
            continue
        extra = e.get("extra") if isinstance(e.get("extra"), dict) else {}
        rows.append(Event(ts=now, vid=vid, sid=sid, uid=uid, uname=uname[:80], src=src, event=e["event"], target=clip(e.get("target")),
                          extra=json.dumps({k: clip(v, 300) for k, v in list(extra.items())[:12]}, ensure_ascii=False), admin=admin))
    Event.objects.bulk_create(rows)
    return len(rows)


def host(ref: str) -> str:
    try:
        return urlparse(ref).hostname or ""
    except ValueError:
        return ""


def summary() -> dict:
    now = int(time.time())
    out = {}
    with connection.cursor() as db:
        def run(sql, *args):
            db.execute(sql, args)
            return db.fetchall()

        for label, span in (("day", 86400), ("week", 7 * 86400), ("month", 30 * 86400)):
            since = now - span
            base = "from events where ts >= %s and admin = 0"
            q = lambda sql, *a: run(sql, since, *a)
            visitors = q(f"select count(distinct vid) {base} and event = 'visit'")[0][0]
            sessions = q(f"select count(distinct sid) {base} and event = 'visit'")[0][0]
            by_src = dict(q(f"select src, count(distinct vid) {base} and event = 'visit' group by src"))
            tg_users = q(f"select count(distinct uid) {base} and uid is not null and event = 'visit'")[0][0]
            starts = q(f"select count(*), count(distinct uid) {base} and event = 'bot_start'")[0]
            durations = [json.loads(x[0] or "{}").get("sec") for x in q(f"select extra {base} and event = 'leave'")]
            durations = sorted(int(float(d)) for d in durations if d and str(d).replace(".", "", 1).isdigit())
            median = durations[len(durations) // 2] if durations else 0

            def top(event: str, limit: int = 15) -> list:
                return [list(r) for r in q(f"select target, count(*), count(distinct vid) {base} and event = %s and target != '' "
                                           f"group by target order by 2 desc limit {limit}", event)]

            devices, platforms, refs = defaultdict(int), defaultdict(int), defaultdict(int)
            for extra, src in q(f"select extra, src {base} and event = 'visit'"):
                x = json.loads(extra or "{}")
                devices[x.get("device") or "?"] += 1
                if x.get("platform"):
                    platforms[x["platform"]] += 1
                ref = x.get("utm") or (f"start={x['start']}" if x.get("start") else "") or host(x.get("ref", ""))
                refs[ref or ("Telegram Mini App" if src == "miniapp" else "напряму")] += 1
            empty = [list(r) for r in q(f"select target, count(*) {base} and event = 'search' and json_extract(extra, '$.found') = '0' "
                                        f"group by target order by 2 desc limit 10")]
            out[label] = {
                "visitors": visitors, "sessions": sessions, "by_src": by_src, "tg_users": tg_users,
                "bot_starts": starts[0], "bot_users": starts[1], "median_sec": median,
                "devices": dict(devices), "platforms": dict(platforms), "refs": dict(sorted(refs.items(), key=lambda kv: -kv[1])[:12]),
                "pages": top("page"), "writes": top("write"), "more": top("more"), "filters": top("filter"),
                "searches": top("search"), "empty_searches": empty, "clicks": top("click"), "partners": top("partner"),
            }
        people = run("""select uid, max(uname), count(distinct sid), max(ts), sum(event = 'write'), min(ts)
            from events where uid is not null and admin = 0 group by uid order by max(ts) desc limit 25""")
        recent = run("""select ts, src, event, target, uname from events
            where admin = 0 and event not in ('leave') order by id desc limit 30""")
        total = run("select count(*), min(ts) from events where admin = 0")[0]
    out["people"] = [{"uid": p[0], "name": p[1], "sessions": p[2], "last": p[3], "writes": p[4], "first": p[5]} for p in people]
    out["recent"] = [{"ts": r[0], "src": r[1], "event": r[2], "target": r[3], "name": r[4]} for r in recent]
    out["total"], out["since"] = total[0], total[1]
    return out
