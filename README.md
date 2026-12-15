# AuxiliumBot

Website and Telegram Mini App for **Auxilium**, a student mutual-help community: a catalogue of verified authors of student works, membership packages for authors, partners and chat rules. One page works as a regular website and as a Mini App inside Telegram (@Auxilium_Helpers_bot). Admins edit everything right on the page, no code changes needed.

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
Telegram bot (aiogram)  ─┐
                         ├─ one process: aiohttp serves static/index.html and the JSON API
Website / Mini App  ─────┘
Admin edits → POST /api/... (Telegram initData or a site session) → data/*.json
```

- Content starts from `static/data.js`; after the first admin edit it lives in `data/` (authors, partners, packages, menu).
- Admin rights are checked on every request: a Telegram `initData` signature in the Mini App or a session token on the website.

## Stack

Python 3.12, aiogram 3, aiohttp, SQLite (statistics), vanilla JS (no framework), Lottie for emoji previews, Docker Compose.

## Quick start

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy the config:
   ```bash
   cp .env.example stack.env      # fill in BOT_TOKEN and your Telegram id in ALLOWED_IDS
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
| `DATA_PATH` | `./data` | Editable data, uploads and statistics |
| `ACCESS_DIR` | `./access` | `AuxiliumBot.json` with extra admins: `{"allowed": [123456789]}` |

## Project layout

```
bot.py          Telegram bot: /start menu, group menu, search from chat, admin login, web server
partners.py     JSON API: authors, partners, packages, menu settings, sessions, uploads
emoji.py        animated emoji library for button icons
stats.py        visit statistics in SQLite
static/         index.html (site + Mini App), data.js (initial content), img/
```
