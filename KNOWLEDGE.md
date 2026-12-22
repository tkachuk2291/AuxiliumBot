# AuxiliumBot — база знаний

Бот @Auxilium_Helpers_bot + сайт/Mini App спільноти «Auxilium»: каталог перевірених авторів студентських робіт,
співпраця й реклама, правила чату. Один і той самий `static/index.html` — Mini App у Telegram і звичайний сайт
`https://server.tail637fbe.ts.net/auxilium/` (Funnel `/auxilium` → `127.0.0.1:8096`).

## Архітектура з 2026-12-16: Django + DRF + React (власник: «в дальнейшем собирай проекты именно на этой связке»)
- Старий aiohttp-процес (bot.py/partners.py/stats.py/emoji.py + static/index.html) замінено. Що куди переїхало:
  partners.py → backend/community/services.py (валідація, дефолти, initData, сесії, коди входу) + views.py (DRF, ТІ САМІ шляхи /api/...);
  JSON-файли data/*.json → моделі Author, Partner, SiteSettings, AdminSession, LoginCode, GroupMenu, Emoji; stats.db → модель Event (таблиця `events`);
  bot.py → community/bot.py, запуск `python manage.py runbot` (контейнер `auxbot`, той самий образ); emoji.py → community/emoji_lib.py;
  static/index.html → frontend/ (React 19 + Vite, base /auxilium/), стилі перенесені 1:1, скриншоти старої і нової версії збігаються.
- Зміна меню бота на сайті збільшує SiteSettings.menu_version → бот раз на 3 с це бачить і робить refresh_menus (замість ON_SETTINGS).
  Повідомлення «✅ Вхід виконано» шле Django напряму через Bot API (community/telegram.py), кнопка «Завершити сесію» обробляється ботом.
- Контейнери: auxilium-api (gunicorn, healthcheck), auxbot (runbot, стартує після healthy api), auxilium-web (nginx на 127.0.0.1:8096: React,
  /api і /admin → api, /uploads і /emoji з DATA_PATH, /static — статика Django admin). Swagger: /auxilium/api/docs/, Django admin: /auxilium/admin/ (user anton,
  пароль у ~/stacks/auxilium/stack.env).
- Дані: ~/stacks/auxilium/data (db.sqlite3 у WAL, uploads/, emoji/). Перенесено командою `manage.py import_legacy <стара data>` 2026-12-16
  (10 авторів, 1 партнер, 1 сесія, 112 емодзі, 595 подій). Стара тека ~/stacks/auxbot/data лишилась як резерв, старий образ — `auxbot-legacy:2026-12-16`.
- Статистика для AdminBot: AuxPlugin виконує в `auxbot` django.setup() + community.stats.summary() (той самий формат JSON).
- Тести: `cd backend && python manage.py test community` (12 тестів: initData, права, автори, налаштування, партнери, вхід, сесії, статистика, upload).

## Джерела контенту (2026-12-11)
- Автори: https://telegra.ph/Professionalnaya-pomoshch-dlya-vas-ot-Auxiium-09-25 (порядок збережено, 10 авторів).
- Правила: https://telegra.ph/Pravila-i-reklama-Auxilium-10-04 ; реклама: https://telegra.ph/Reklamn%D1%96-poslugi-09-06
- Тексти брались через `api.telegra.ph/getPage/<path>?return_content=true`, картинки скачані в `static/img`.
- Сторінку «Документи» (довідки/медкнижки) свідомо НЕ переносили — продаж підробних офіційних документів.
- Костя: на сторінках два різні ніки; взято найсвіжіший (сторінка 2022) — `@lakosta_xxxx` («Констянтин Марченко»);
  `@lakosta_xxx` («Костянтин ТОП») — інший акаунт. Міняється в `static/data.js` (admins + автор).

## Рішення власника (2026-12-11)
- Співпраця: замість старих тарифів (1500/+500/+250/1000) — один абонемент **8500 грн/рік**: місце серед перевірених
  авторів (закріп + каталог), постинг раз на 3 дні. Блок `services.membership` (perks/terms/steps).
- Правила — українською. У картках авторів лише кнопка «Написати» (без «Подзвонити»/сайт/відгуки — їх немає в
  оригіналі як кнопок; телефони залишились текстом опису, як на telegra.ph). Сайт SimpleStudy прибрано з опису.
- Прибрано банер з ноутбуком на головній; кнопка в шапці — «Приєднатися до групи» (t.me/auxik_doc19; старий @student_proud не існує), на вузьких
  екранах «Приєднатися».
- Правила: без картинки, у форматі сайту — hero, сітка «Заборонено», картка «Реклама в чаті — платно» з кнопкою на
  «Співпрацю», один блок контактів «Залишились питання?». Контакти більше не дублюються (з футера прибрані).
- Сторінку «Документи» власник просив ще раз — відмовлено вдруге.
- «Співпраця»: прибрано вступ (текст, цитата, кнопки адмінів) і обидва фото (дівчина, мавпа) — сторінка починається
  з картки абонемента. Усі автори мають плашку «✓ Перевірений автор», «Адмін спільноти» прибрано.
- Вкладка «Партнери» (`#partners`, partners.py): шаблонів більше немає (власник заплутався) — одна кнопка «＋ Додати партнера»
  з фіксованими полями (назва, фото, опис, послуги-список, ціна, кнопка, теги, «Реклама»). Картка зберігає `blocks`
  ({type,label,value}); ↑↓/Редагувати/Видалити для адмінів. Дані: data/partners.json, фото data/uploads/.
- Автори редагуються в Mini App адмінами: «＋ Додати автора», на кожній картці ↑↓/Редагувати/Видалити. Сервер:
  GET/POST /api/authors (POST — увесь список, тільки адмін). Поки data/authors.json немає — показується static/data.js;
  перше збереження переносить список у data/authors.json, далі джерело — він (data.js лише запасний).
- Фільтри предметів: один предмет за раз, повторне натискання знімає; після вибору скрол до першої картки;
  кнопка «✕ Очистити фільтри» біля лічильника (скидає предмет і пошук). Hover чипів лише для миші.
- Статистика (stats.py, data/stats.db, таблиця events): клієнт шле пачки на POST /api/t (sendBeacon), події
  visit/page/search(found, where)/filter/more/write/click/partner/leave(sec) + bot_start з /start. vid — localStorage,
  sid — на завантаження; src miniapp|site; initData перевіряється на сервері → uid/ім'я; admin=1 для адмінів (виключаються
  зі зведення). IP не зберігаємо, ліміт 120 запитів/хв на адресу. stats.summary() → AdminBot AuxPlugin (docker exec).
- Адміни Auxilium = ALLOWED_IDS (власник, завжди) ∪ `allowed` з /access/AuxiliumBot.json (volume
  ~/.local/share/adminbot/access:ro). Список ведеться в AdminBot → AuxiliumBot → «Функции» → «👑 Админы» (додати/змінити ім'я/прибрати).
  /api/partners/me логує «Owner check» (has_init, valid, owner, init_keys) — для діагностики. Тестовий партнер «Паперовий сервіс» (друк/скан/оформлення, кнопка на @ant2291).
- Рекламу продавця довідок (telegra.ph/DOKUMENTY-02-21) у будь-якому вигляді — з текстом, без тексту, «стиль і фото
  під іншого рекламодавця» — не робимо; власнику відмовлено.
- Футер лише на десктопі (≥900px, де немає нижньої панелі); у Mini App (`body.in-tg`) і на мобільному сайті схований.

## Устройство
- `static/data.js` — весь контент (`window.AUX`): автори (handle, name з Telegram, img, headline, about/sections,
  phone/site/reviews, badges, tags), правила, пакети реклами.
- `static/index.html` — дизайн (графіт + золото, Cormorant Garamond/Inter), роутинг по `#authors|#services|#rules`,
  пошук: нормалізація укр/рус (і/и/е), синоніми (вишка, англ, курсач…), основа слова, чипи-фільтри по тегах,
  `?q=`/`?tag=` у URL. У Telegram t.me-посилання відкриваються через `openTelegramLink`, вертикальні свайпи вимкнені.
- `bot.py` — aiogram: /start з кнопками Mini App (розділи), будь-який текст у чаті → кнопка «Показати результати»
  з `?q=`; aiohttp віддає `static/` на :8080. JSON-логи (`bot: auxbot`).

## Деплой
- З 2026-12-16: `cd ~/AuxiliumBot && docker compose -p auxilium --env-file ~/stacks/auxilium/stack.env up -d --build` (токен і секрети в stack.env, 600).
  Нижче — історичні нотатки старої версії; шляхи partners.py/static/... тепер у backend/community і frontend/src.
- `docker compose -p auxbot --project-directory ~/AuxiliumBot -f ~/AuxiliumBot/docker-compose.yml --env-file ~/stacks/auxbot/stack.env up -d --build`
  (токен у `~/stacks/auxbot/stack.env`, 600). У `~/AdminBot/bots.json` (моніторинг).
- Скріншоти для перевірки дизайну: playwright у job tmp (390×844 і 1440×900).
- Вхід адмінів на сайті (комп/браузер) — лише через бота, на сайті посилання входу немає. Адмінам у /start є кнопка
  «🔐 Вхід на сайт (для адмінів)» (і команда /admin) → partners.create_login → одноразовий код 15 хв у пам'яті →
  бот шле посилання `<APP_URL>?login=<code>` → сайт POST /api/login/redeem → сесія (data/sessions.json, 30 днів, sid),
  токен у localStorage `aux_admin`, заголовок X-Session; ?login прибирається з адреси. Після входу бот шле
  «✅ Вхід виконано (пристрій)» з кнопкою «🚪 Завершити цю сесію» (sess_end:<sid>). Внизу сайту для адміна
  «👑 Ви увійшли як адмін · Вийти» (POST /api/logout). Права перевіряються щоразу через owners().
- Фільтр з картки автора: натиснутий тег на картці → цей автор перший (клас .pinned), решта як завжди; чипи зверху,
  відтискання чи «Очистити фільтри» скидають закріплення.
- Bot створюється з AiohttpSession(timeout=15): після рестарту перший long-poll якось висів ~2 хв (NAT рве з’єднання), бот відповів на /start із запізненням. З таймаутом 15 с перепідключення ≈25 с.

## Зміни 2026-12-14
- /start: власник спробував «💈 AUXILIUM 💈 …» і повернув старий текст/кнопки («✦ Auxilium — спільнота…»), це дефолт
  (DEFAULT_TEXT/DEFAULT_BUTTONS у partners.py). Пункт власника «медкнижки/довідки» НЕ додавати.
- Меню бота редагується в Mini App: адмін → внизу «🤖 Меню бота: текст і кнопки» → текст (HTML b/i/u/s), анімація
  (message_effect_id, лише в приваті; дефолт 🔥), кнопки {text, kind tab|url|group, value, same(в ряд, ≤3), color
  ""|primary|success|danger → Bot API `style`}, ↑↓/🗑/＋, «↺ Як було спочатку», превʼю. Зберігається в settings.json
  (text/buttons/effect), бот читає при кожному /start. Погане HTML/ефект → бот шле текст без тегів і без ефекту.
- Анімовані іконки кнопок: поле `icon` (custom_emoji_id) → Bot API `icon_custom_emoji_id`; працює лише якщо власник бота
  має Telegram Premium (інакше Telegram відхиляє → бот повторює без іконок і ефекту). Бібліотека emoji.py: data/emoji/
  index.json + файли .tgs; при старті тягне getForumTopicIconStickers (112 шт.), адмін надсилає боту в приват
  premium-емодзі → додаються (source=admin, показуються першими). GET /api/emoji, файли /emoji/. Пікер «✨» у редакторі,
  превʼю через lottie_light (cdnjs) + DecompressionStream.
- Групи: бот реагує лише на `/start-help` | `/start_help[@bot]` і лише від owners() (той самий список, що має доступ
  до редагування: ALLOWED_IDS + AdminBot «👑 Админы»); решті мовчить. /start, /admin, пошук і емодзі — лише в приваті.
  У групі web_app-кнопки заборонені → вкладки ведуть на `t.me/<bot>?startapp=<tab>` (якщо getMe.has_main_web_app)
  інакше одразу сайт `APP_URL?tab=<tab>` (власник хоче, щоб «Відкрити Auxilium» відкривала сайт одразу). Без кнопки входу. Команда-повідомлення видаляється,
  якщо бот адмін групи. Mini App читає `start_param` як вкладку (home = головна).
- Кнопки Mini App ведуть на `APP_URL?tab=<page>`, НЕ `#page`: Telegram дописує `#tgWebAppData…` і затирав хеш →
  завжди відкривались «Автори». Сторінка: START_PAGE = ?tab || хеш до першого #&=?.
- data/settings.json (GET/POST /api/settings, POST лише адмін): `group` (посилання на групу: бот, шапка, контакти)
  і `packages` [{id,title,months,price,old,promo,until,hit,note}]. Нема файлу → дефолт з partners.py/data.js:
  рік 8500 (було 12000, «Найвигідніше»), пів року 6000 (було 8000).
- «Співпраця»: картки пакетів з перекресленою ціною, −% і економією, ≈грн/міс і /день, «Оформити» → адмін з ?text.
  Акція активна, якщо old > price і (until порожній або ≥ сьогодні); після until показується стара ціна.
  Адміни: «✎ Режим редагування» → ↑↓/Змінити/🗑, «＋ Додати пакет», «🔗 Посилання на групу».
- 2026-12-14 (пізніше): УСІ кнопки розділів (tab) і в приваті, і в групі — звичайні url на сайт `APP_URL?tab=<tab>` (власник: «всі кнопки хай відкривають сайт»), web_app лишився тільки в кнопці меню чату «Auxilium» (там адмін бачить редактор через initData). «✦ Відкрити Auxilium» = url на сайт. Новий kind `bot` («🤖 Бот Auxilium», зелена) → t.me/<bot>, показується лише в групі.
- Меню в групах оновлюються на місці: після /start-help бот запамʼятовує повідомлення в data/menus.json (одне на чат; попереднє меню в цьому чаті видаляє). Після збереження text/buttons/effect/group у редакторі partners.ON_SETTINGS → bot.refresh_menus редагує всі ці повідомлення (з іконками → без → без HTML); видалені/старі (not found, can't be edited) забуває.
- Старе меню (надіслане до відстеження) підхоплюється: адмін відповідає (Reply) на нього `/start-help` → бот не шле нове, а запамʼятовує це повідомлення і одразу редагує його (refresh_menus).
- Головний Mini App увімкнено в BotFather (has_main_web_app=true, 2026-12-14). У групах кнопки, що ведуть на сайт (tab або url, що починається з APP_URL), перетворюються на `t.me/<bot>?startapp=<tab|home>` — Mini App у самому Telegram; ME.main_app оновлюється getMe при кожному /start-help і refresh_menus. У приваті — як просив власник — звичайні посилання на сайт. Відстежуване меню: група «Взаємодопомога студентів Auxilium» (-1001281325652).
- УТОЧНЕННЯ власника: «відкривати сайт» = Mini App у Telegram, а не браузер. Тепер: приват — web_app кнопки (і «Показати результати»), група — t.me/<bot>?startapp=<tab>. Звичайні посилання лише для «Своє посилання»/група/бот.

Public access goes through Funnel on port 443 only (`sudo tailscale funnel --bg --https=443 --set-path /auxilium http://127.0.0.1:8096`). Port 8443 is public too (old links still work there); never use `tailscale serve` on 443/8443, it drops Funnel for the whole port.
