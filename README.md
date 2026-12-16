# AuxiliumBot

Website and Telegram Mini App on **Django + DRF + React** for **Auxilium**, a student mutual-help community: a catalogue of verified authors of student works, membership packages for authors, partners and chat rules. One page works as a regular website and as a Mini App inside Telegram (@Auxilium_Helpers_bot). Admins edit everything right on the page, no code changes needed.

## Live

- 🌐 Website: **https://server.tail637fbe.ts.net:8443/auxilium/**
- 🤖 Telegram bot / Mini App: **[@Auxilium_Helpers_bot](https://t.me/Auxilium_Helpers_bot)**

Both are the real, working community site — open to everyone, no sign-up. The admin editing tools are visible only to the community's admins.

## What it does

**For students**
- **Authors** — verified authors with photo, description and subjects. Search understands slang and both Ukrainian and Russian spelling (`вишка`, `курсач з права`, `англ`, a nickname). Subject filters, a "Write" button opens a chat with the author.
- **Cooperation** — membership packages for authors (for example a year and half a year) with a crossed-out old price, discount, price per month and per day; a promotion can end on a date by itself. "Order" opens a chat with the admin with a ready message.
- **Partners** — services the community trusts, with search.
- **Chat rules** — what is forbidden, how advertising works, admin contacts and the group link.
- Write any subject to the bot, and it offers the matching authors.

**For admins** (owner from `ALLOWED_IDS` plus extra admins from the access file)
- Add, edit, reorder and delete authors and partners, upload photos.
- Edit packages and promotions: price, old price, promotion label and end date, "best offer" badge.
- Edit the bot's `/start` menu: welcome text, buttons, button colours, an animation effect and animated premium-emoji icons per button, with a live preview.
- Group link in one place.
- In a group, an admin sends `/start-help` and the bot posts the menu (only admins from the list can do it). The menu message is updated in place every time an admin saves changes.
- Admin login on a computer only through the bot: a one-time link, a 30-day session, "end session" button.
- Visit statistics (pages, searches, clicks, devices) for the owner's admin panel.

## How it works

```
                      ┌─ Nginx (auxilium-web) ── React build: site + Mini App
browser / Mini App ───┤        ├── /api/*   ─┐
                      │        ├── /admin/* ─┼─► gunicorn + Django / DRF (auxilium-api) ─► SQLite (WAL)
                      │        └── /uploads, /emoji (photos, animated emoji)        ▲
Telegram ─────────────┴─► aiogram bot = `manage.py runbot` (auxbot) ── Django ORM ──┘
```

- **Backend — Django + Django REST Framework** (`backend/`, app `community`): models for authors, partners, packages and bot menu settings, admin sessions, one-time login codes, analytics events, group menus and the emoji library. All writes are admin-only.
- **Auth** — a custom DRF authentication class checks the Telegram Mini App `initData` HMAC signature (header `X-Init-Data`) or a 30-day site session (`X-Session`), issued from a one-time link the bot sends to admins. Admin list = `ALLOWED_IDS` + the access file managed in the owner's admin bot.
- **Bot** — aiogram 3 runs as a Django management command in its own container on the same database. When an admin saves the menu on the site, the bot sees the new menu version and edits the menu messages in all groups in place.
- **Frontend — React 19 + Vite** (`frontend/`): the whole site/Mini App with search (Ukrainian/Russian normalisation, synonyms, word stems, highlight), subject filters, editors for authors, partners, packages and the bot menu with animated premium-emoji (Lottie) previews.
- **API docs** — OpenAPI schema and Swagger UI by drf-spectacular: `/auxilium/api/docs/`. Django admin: `/auxilium/admin/`.
- **Analytics** — the page sends batched beacons to `/api/t` (no IP stored, rate-limited); `manage.py stats_summary` prints the report used by the owner's admin bot.

## Stack

Python 3.13, Django 5.2, Django REST Framework, drf-spectacular, aiogram 3, gunicorn, SQLite · React 19, Vite · Nginx, Docker Compose.

## Quick start

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the config:
   ```bash
   cp .env.example stack.env      # BOT_TOKEN, your Telegram id in ALLOWED_IDS, a Django secret key
   ```
2. Publish port `8096` over HTTPS, for example `tailscale funnel --bg --https=8443 --set-path /auxilium http://127.0.0.1:8096`, and put the address into `WEBAPP_URL`.
3. Start:
   ```bash
   docker compose --env-file stack.env up -d --build
   ```
4. Optional: in @BotFather → Bot Settings → Configure Mini App → enable it with the same URL. Then buttons in groups open the Mini App right inside Telegram.

Open the bot, press **/start**, then open the Mini App: as the owner you see the edit buttons.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `BOT_TOKEN` | — | Telegram bot token |
| `ALLOWED_IDS` | — | Owner ids: always admins |
| `WEBAPP_URL` | — | HTTPS address of the site |
| `DJANGO_SECRET_KEY` | — | Django secret key |
| `PUBLIC_HOST` / `PUBLIC_ORIGIN` | — | Public host name and origin (allowed hosts, CSRF for the Django admin) |
| `SCRIPT_NAME` | `/auxilium` | URL prefix the site is published under |
| `DATA_PATH` | `./data` | Database, uploaded photos and emoji |
| `ACCESS_DIR` | `./access` | `AuxiliumBot.json` with extra admins: `{"allowed": [123456789]}` |
| `WEB_PORT` | `8096` | Local port of Nginx |
| `DJANGO_SUPERUSER_*` | — | Optional Django admin account created on start |

## Project layout

```
backend/
  config/                   Django settings and URLs
  community/
    models.py               authors, partners, settings, sessions, login codes, events, menus, emoji
    services.py             validation, defaults, Telegram initData check, sessions and login codes
    auth.py                 DRF authentication (initData / session) and admin permission
    views.py, urls.py       REST API (same paths the page uses: /api/authors, /api/partners, …)
    serializers.py          OpenAPI schema of every request and response
    stats.py                analytics beacons and the summary report
    bot.py, emoji_lib.py    Telegram bot and the animated emoji library
    management/commands/    runbot, stats_summary, import_legacy
    tests.py                API tests: auth, validation, ordering, login flow, analytics
frontend/
  src/App.jsx               routing between tabs, admin state, modals
  src/components/           Authors, Services, Partners, Rules, editors (Sheets), emoji
  src/lib/                  API client, Telegram helpers, search, analytics
compose.yml                 api + bot + web
```

## Tests

```bash
cd backend && python manage.py test community
```
