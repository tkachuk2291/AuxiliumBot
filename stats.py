import json
import os
import sqlite3
import threading
import time
from collections import defaultdict, deque
from pathlib import Path
from urllib.parse import urlparse

from aiohttp import web

import partners

DB = Path(os.getenv("DATA_DIR", "/app/data")) / "stats.db"
EVENTS = {"visit", "page", "search", "filter", "more", "write", "click", "partner", "leave", "bot_start"}
_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=10)
    db.execute("""create table if not exists events (
        ts integer, vid text, sid text, uid integer, uname text, src text, event text, target text, extra text, admin integer)""")
    db.execute("create index if not exists events_ts on events(ts)")
    return db


def record(rows: list[tuple]) -> None:
    with _lock:
        db = connect()
        db.executemany("insert into events values (?,?,?,?,?,?,?,?,?,?)", rows)
        db.commit()
        db.close()


def bot_start(user_id: int, name: str, username: str, payload: str) -> None:
    admin = int(user_id in partners.owners())
    who = f"{name} @{username}" if username else name
    record([(int(time.time()), f"tg{user_id}", "", user_id, who[:80], "bot", "bot_start", payload[:100], "", admin)])


def allowed(key: str) -> bool:
    now = time.time()
    hits = _hits[key]
    while hits and now - hits[0] > 60:
        hits.popleft()
    if len(hits) >= 120:
        return False
    hits.append(now)
    return True


def clip(value, size: int = 200) -> str:
    return str(value if value is not None else "")[:size]


async def track(request: web.Request) -> web.Response:
    peer = request.headers.get("X-Forwarded-For", request.remote or "").split(",")[0].strip()
    if not allowed(peer):
        return web.Response(status=429)
    try:
        body = json.loads(await request.text())
    except ValueError:
        return web.Response(status=400)
    user = partners.check_init(str(body.get("init", ""))) or partners.session_user(str(body.get("sess", "")))
    uid = user.get("id") if user else None
    uname = ""
    if user:
        uname = " ".join(x for x in (user.get("first_name"), user.get("last_name")) if x)
        if user.get("username"):
            uname += f" @{user['username']}"
    admin = int(bool(uid and uid in partners.owners()))
    src = "miniapp" if body.get("src") == "miniapp" else "site"
    vid, sid = clip(body.get("vid"), 40), clip(body.get("sid"), 40)
    now = int(time.time())
    rows = []
    for e in (body.get("events") or [])[:25]:
        if not isinstance(e, dict) or e.get("event") not in EVENTS or e["event"] == "bot_start":
            continue
        extra = e.get("extra") if isinstance(e.get("extra"), dict) else {}
        rows.append((now, vid, sid, uid, uname[:80], src, e["event"], clip(e.get("target")),
                     json.dumps({k: clip(v, 300) for k, v in list(extra.items())[:12]}, ensure_ascii=False), admin))
    if rows:
        record(rows)
    return web.Response(status=204)


def host(ref: str) -> str:
    try:
        return urlparse(ref).hostname or ""
    except ValueError:
        return ""


def summary() -> dict:
    db = connect()
    now = int(time.time())
    out = {}
    for label, span in (("day", 86400), ("week", 7 * 86400), ("month", 30 * 86400)):
        since = now - span
        q = lambda sql, *a: db.execute(sql, (since, *a)).fetchall()
        base = "from events where ts >= ? and admin = 0"
        visitors = q(f"select count(distinct vid) {base} and event = 'visit'")[0][0]
        sessions = q(f"select count(distinct sid) {base} and event = 'visit'")[0][0]
        by_src = dict(q(f"select src, count(distinct vid) {base} and event = 'visit' group by src"))
        tg_users = q(f"select count(distinct uid) {base} and uid is not null and event = 'visit'")[0][0]
        starts = q(f"select count(*), count(distinct uid) {base} and event = 'bot_start'")[0]
        durations = [json.loads(x[0]).get("sec") for x in q(f"select extra {base} and event = 'leave'")]
        durations = sorted(int(float(d)) for d in durations if d and str(d).replace(".", "", 1).isdigit())
        median = durations[len(durations) // 2] if durations else 0

        def top(event: str, limit: int = 15) -> list:
            return q(f"select target, count(*), count(distinct vid) {base} and event = ? and target != '' "
                     f"group by target order by 2 desc limit {limit}", event)

        devices, platforms, refs = defaultdict(int), defaultdict(int), defaultdict(int)
        for extra, src in q(f"select extra, src {base} and event = 'visit'"):
            x = json.loads(extra or "{}")
            devices[x.get("device") or "?"] += 1
            if x.get("platform"):
                platforms[x["platform"]] += 1
            ref = x.get("utm") or (f"start={x['start']}" if x.get("start") else "") or host(x.get("ref", ""))
            refs[ref or ("Telegram Mini App" if src == "miniapp" else "напряму")] += 1
        empty = q(f"select target, count(*) {base} and event = 'search' and json_extract(extra, '$.found') = '0' "
                  f"group by target order by 2 desc limit 10")
        out[label] = {
            "visitors": visitors, "sessions": sessions, "by_src": by_src, "tg_users": tg_users,
            "bot_starts": starts[0], "bot_users": starts[1], "median_sec": median,
            "devices": dict(devices), "platforms": dict(platforms), "refs": dict(sorted(refs.items(), key=lambda kv: -kv[1])[:12]),
            "pages": top("page"), "writes": top("write"), "more": top("more"), "filters": top("filter"),
            "searches": top("search"), "empty_searches": empty, "clicks": top("click"), "partners": top("partner"),
        }
    people = db.execute("""select uid, max(uname), count(distinct sid), max(ts), sum(event = 'write'), min(ts)
        from events where uid is not null and admin = 0 group by uid order by max(ts) desc limit 25""").fetchall()
    recent = db.execute("""select ts, src, event, target, uname from events
        where admin = 0 and event not in ('leave') order by rowid desc limit 30""").fetchall()
    total = db.execute("select count(*), min(ts) from events where admin = 0").fetchone()
    db.close()
    out["people"] = [{"uid": p[0], "name": p[1], "sessions": p[2], "last": p[3], "writes": p[4], "first": p[5]} for p in people]
    out["recent"] = [{"ts": r[0], "src": r[1], "event": r[2], "target": r[3], "name": r[4]} for r in recent]
    out["total"], out["since"] = total[0], total[1]
    return out


def setup(app: web.Application) -> None:
    connect().close()
    app.router.add_post("/api/t", track)
