import { useEffect, useRef, useState } from "react";
import { papi, toast } from "../lib/api";
import { EmojiAnim, EmojiPicker, useEmojiLib } from "./emoji";

const HINTS = {
  title: "Назва партнера", image: "Фото або банер", text: "Будь-який текст: абзаци, емодзі, посилання", list: "Кожен пункт з нового рядка",
  price: "Наприклад: від 3 грн / сторінка", button: "Текст кнопки й посилання", tags: "Через кому — для пошуку", ad: "Позначка «Реклама» на картці",
};

export const PARTNER_FIELDS = [
  { type: "title", label: "Назва" }, { type: "image", label: "Фото" }, { type: "text", label: "Опис" }, { type: "list", label: "Послуги" },
  { type: "price", label: "Ціна" }, { type: "button", label: "Кнопка" }, { type: "tags", label: "Теги для пошуку" }, { type: "ad", label: "Позначка «Реклама»" },
];

export const emptyValue = (type) => (type === "button" ? { text: "", link: "" } : type === "tags" ? [] : type === "ad" ? false : "");

export function authorFields(a) {
  return [
    { key: "name", type: "title", label: "Ім'я", value: a.name || "", ph: "Ім'я або назва", max: 80 },
    { key: "handle", type: "price", label: "Нік у Telegram", value: a.handle ? "@" + a.handle : "", ph: "@username", max: 41 },
    { key: "img", type: "image", label: "Фото (необов'язково — інакше будуть ініціали)", value: a.img || "" },
    { key: "headline", type: "price", label: "Коротко (під ім'ям)", value: a.headline || "", ph: "Напр.: Курсові, дипломні, магістерські", max: 300 },
    { key: "about", type: "text", label: "Про автора (абзаци — через порожній рядок)", value: (a.about || []).join("\n\n"), ph: "Розкажи про автора, умови, досвід…" },
    { key: "sections", type: "text", label: "Розділи (необов'язково): блоки через порожній рядок, перший рядок блоку — заголовок",
      value: (a.sections || []).map((s) => `${s.title}\n${s.text}`).join("\n\n"), ph: "📄 Гуманітарні науки\nРеферати, есе, курсові…" },
    { key: "tags", type: "tags", label: "Предмети й теги (через кому) — по них фільтри й пошук", value: a.tags || [], ph: "Курсові, Право, Англійська" },
    { key: "badges", type: "tags", label: "Плашки (через кому)", value: a.badges || [], ph: "Без передплати, 8 років досвіду" },
  ];
}

export function authorFromFields(fields) {
  const f = Object.fromEntries(fields.map((b) => [b.key, b.value]));
  return {
    name: String(f.name).trim(), handle: String(f.handle).trim().replace(/^@/, "").replace(/^https?:\/\/t\.me\//, ""),
    img: f.img || "", headline: String(f.headline).trim(),
    about: String(f.about).split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean),
    sections: String(f.sections).split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean).map((s) => { const [t, ...r] = s.split("\n"); return { title: t.trim(), text: r.join("\n").trim() }; }),
    tags: f.tags, badges: f.badges,
  };
}

function useLockScroll() {
  useEffect(() => { document.body.style.overflow = "hidden"; return () => { document.body.style.overflow = ""; }; }, []);
}

function Field({ b, onChange, onPickImage }) {
  const ph = b.ph || HINTS[b.type] || "";
  const set = (value) => onChange({ ...b, value });
  const lab = <label>{b.label}</label>;
  if (b.type === "title" || b.type === "price") return <>{lab}<input type="text" maxLength={b.max || 120} value={b.value} placeholder={ph} onChange={(e) => set(e.target.value)} /></>;
  if (b.type === "text" || b.type === "list") return <>{lab}<textarea maxLength={6000} value={b.value} placeholder={ph} onChange={(e) => set(e.target.value)} /></>;
  if (b.type === "tags") {
    return <>{lab}<input type="text" maxLength={600} defaultValue={(b.value || []).join(", ")} placeholder={ph}
      onChange={(e) => set(e.target.value.split(",").map((s) => s.trim()).filter(Boolean))} /></>;
  }
  if (b.type === "button") {
    return (
      <>
        {lab}
        <input type="text" maxLength={40} value={b.value?.text || ""} placeholder="Текст кнопки, напр. Написати" onChange={(e) => set({ ...b.value, text: e.target.value })} />
        <input type="text" maxLength={500} value={b.value?.link || ""} placeholder="@нік або https://…" style={{ marginTop: 8 }} onChange={(e) => set({ ...b.value, link: e.target.value })} />
      </>
    );
  }
  if (b.type === "ad") return <label className="check"><input type="checkbox" checked={!!b.value} onChange={(e) => set(e.target.checked)} /> {b.label}</label>;
  if (b.type === "image") {
    return (
      <>
        {lab}
        <div className="imgpick" onClick={onPickImage}>
          {b.value && <img src={b.value} alt="" />}
          <span>{b.uploading ? "Завантажую…" : b.value ? "Натисни, щоб замінити фото" : "Натисни, щоб завантажити фото"}</span>
        </div>
        {b.value && <button className="btn ghost sm" style={{ marginTop: 8 }} onClick={(e) => { e.preventDefault(); set(""); }}>Прибрати фото</button>}
      </>
    );
  }
  return null;
}

export function CardSheet({ title, initial, onSave, onClose }) {
  const [fields, setFields] = useState(initial);
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const target = useRef(-1);
  useLockScroll();
  const update = (i, b) => setFields((f) => f.map((x, k) => (k === i ? b : x)));
  const upload = async () => {
    const f = file.current.files[0], i = target.current;
    if (!f || i < 0) return;
    setFields((all) => all.map((x, k) => (k === i ? { ...x, uploading: true } : x)));
    const fd = new FormData();
    fd.append("file", f);
    try {
      const r = await papi("api/partners/upload", { method: "POST", body: fd });
      setFields((all) => all.map((x, k) => (k === i ? { ...x, value: r.url, uploading: false } : x)));
    } catch (e) {
      alert(e.message);
      setFields((all) => all.map((x, k) => (k === i ? { ...x, uploading: false } : x)));
    }
    file.current.value = "";
  };
  const save = async () => {
    setBusy(true);
    try { await onSave(fields.map(({ uploading, ...rest }) => rest)); } catch (e) { alert(e.message); }
    setBusy(false);
  };
  return (
    <div className="modal on" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="sheet">
        <h3 className="serif">{title}</h3>
        <div>{fields.map((b, i) => <Field key={i} b={b} onChange={(nb) => update(i, nb)} onPickImage={() => { target.current = i; file.current.click(); }} />)}</div>
        <input type="file" ref={file} accept="image/*" hidden onChange={upload} />
        <div className="row2"><button className="btn ghost" onClick={onClose}>Скасувати</button><button className="btn gold" disabled={busy} onClick={save}>Зберегти</button></div>
      </div>
    </div>
  );
}

function KModal({ title, children, onSave, onClose }) {
  return (
    <div className="modal on" onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="sheet">
        <h3 className="serif">{title}</h3>
        <div>{children}</div>
        <div className="row2"><button className="btn ghost" onClick={onClose}>Скасувати</button><button className="btn gold" onClick={onSave}>Зберегти</button></div>
      </div>
    </div>
  );
}

export function PlanSheet({ plan, onSave, onClose }) {
  const [p, setP] = useState({ title: "", months: 12, price: "", old: "", promo: "Акція", until: "", hit: false, note: "", ...(plan || {}) });
  const set = (k) => (e) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const save = () => {
    if (!String(p.title).trim() || !(+p.price > 0)) return toast("⚠️ Вкажи назву і ціну");
    onSave(p);
  };
  return (
    <KModal title={plan ? "Редагувати пакет" : "Новий пакет"} onSave={save} onClose={onClose}>
      <label htmlFor="k-title">Назва</label><input type="text" id="k-title" value={p.title} placeholder="Абонемент на рік" onChange={set("title")} />
      <div className="two">
        <div><label htmlFor="k-price">Ціна, грн</label><input type="number" id="k-price" inputMode="numeric" min="1" value={p.price} onChange={set("price")} /></div>
        <div><label htmlFor="k-months">Термін, місяців</label><input type="number" id="k-months" inputMode="numeric" min="1" value={p.months} onChange={set("months")} /></div>
      </div>
      <div className="two">
        <div><label htmlFor="k-old">Стара ціна (перекреслена)</label><input type="number" id="k-old" inputMode="numeric" placeholder="порожньо — без акції" value={p.old || ""} onChange={set("old")} /></div>
        <div><label htmlFor="k-until">Акція до (необовʼязково)</label><input type="date" id="k-until" value={p.until} onChange={set("until")} /></div>
      </div>
      <label htmlFor="k-promo">Напис акції</label><input type="text" id="k-promo" value={p.promo} placeholder="Акція, Новорічна знижка…" onChange={set("promo")} />
      <div className="hint">Акція показується, коли стара ціна більша за нову. Після дати «Акція до» знижка зникає сама і діє стара ціна.</div>
      <label htmlFor="k-note">Примітка під ціною (необовʼязково)</label><input type="text" id="k-note" value={p.note} placeholder="Наприклад: перші 10 місць" onChange={set("note")} />
      <label className="check"><input type="checkbox" checked={!!p.hit} onChange={set("hit")} /> Позначка «★ Найвигідніше»</label>
    </KModal>
  );
}

export function GroupSheet({ group, onSave, onClose }) {
  const [v, setV] = useState(group);
  return (
    <KModal title="Посилання на групу" onSave={() => onSave(v)} onClose={onClose}>
      <label htmlFor="k-group-url">Куди веде «Приєднатися до групи»</label>
      <input type="text" id="k-group-url" value={v} placeholder="https://t.me/... або @нік" onChange={(e) => setV(e.target.value)} />
      <div className="hint">Діє одразу на сайті, в Mini App і на кнопці в боті.</div>
    </KModal>
  );
}

const TAB_NAMES = { "": "Mini App: головна", authors: "Mini App: Автори", services: "Mini App: Співпраця", partners: "Mini App: Партнери", rules: "Mini App: Правила" };
const EFFECTS = [["", "Без анімації"], ["5104841245755180586", "🔥 Вогонь"], ["5046509860389126442", "🎉 Конфеті"], ["5159385139981059251", "❤️ Серця"], ["5107584321108051014", "👍 Лайк"]];
const COLORS = [["", "⚪ Звичайна"], ["primary", "🔵 Синя"], ["success", "🟢 Зелена"], ["danger", "🔴 Червона"]];

function safeHtml(text) {
  const marked = text.replace(/<(?!\/?(b|i|u|s)>)[^>]*>/g, "").replace(/&/g, "&amp;").replace(/<(\/?)(b|i|u|s)>/g, "\u0001$1$2\u0002")
    .replace(/</g, "&lt;").replace(/\u0001/g, "<").replace(/\u0002/g, ">");
  return { __html: marked };
}

function MenuRow({ b, i, n, onChange, onMove, onDelete, onIcon }) {
  const kindValue = b.kind === "tab" ? "tab:" + b.value : b.kind;
  const setKind = (v) => onChange(v.startsWith("tab:") ? { ...b, kind: "tab", value: v.slice(4) } : { ...b, kind: v, value: v === "url" ? (b.kind === "url" ? b.value : "") : "" });
  return (
    <div className="mb">
      <div className="r">
        <button className="ib m-icon" title="Анімація" onClick={(e) => { e.preventDefault(); onIcon(i); }}>{b.icon ? <EmojiAnim id={b.icon} /> : "✨"}</button>
        <input type="text" className="m-text" value={b.text} placeholder="Текст кнопки" maxLength={64} onChange={(e) => onChange({ ...b, text: e.target.value })} />
        <select className="m-kind" value={kindValue} onChange={(e) => setKind(e.target.value)}>
          {Object.entries(TAB_NAMES).map(([v, t]) => <option key={v} value={"tab:" + v}>{t}</option>)}
          <option value="group">Група (посилання з налаштувань)</option>
          <option value="bot">Бот (видно лише в групі)</option>
          <option value="url">Своє посилання…</option>
        </select>
      </div>
      {b.kind === "url" && <div className="r"><input type="text" className="m-url" value={b.value} placeholder="https://… або @нік" onChange={(e) => onChange({ ...b, value: e.target.value })} /></div>}
      <div className="r">
        <select className="m-color" value={b.color || ""} onChange={(e) => onChange({ ...b, color: e.target.value })}>
          {COLORS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
        </select>
        <label className="same"><input type="checkbox" checked={!!b.same} disabled={!i} onChange={(e) => onChange({ ...b, same: e.target.checked })} /> поруч з попередньою</label>
        <button className="ib" disabled={!i} onClick={(e) => { e.preventDefault(); onMove(i, -1); }}>↑</button>
        <button className="ib" disabled={i >= n - 1} onClick={(e) => { e.preventDefault(); onMove(i, 1); }}>↓</button>
        <button className="ib" onClick={(e) => { e.preventDefault(); onDelete(i); }}>🗑</button>
      </div>
    </div>
  );
}

export function MenuSheet({ settings, onSave, onClose }) {
  const [menu, setMenu] = useState({ text: settings.text, effect: settings.effect || "", buttons: settings.buttons.map((b) => ({ ...b })) });
  const [pick, setPick] = useState(-1);
  useEmojiLib(menu.buttons.some((b) => b.icon) || pick >= 0);
  const L = menu.buttons;
  const setButtons = (buttons) => setMenu({ ...menu, buttons });
  const rows = [];
  L.forEach((b, i) => { if (b.same && i && rows.at(-1).length < 3) rows.at(-1).push(b); else rows.push([b]); });
  const save = () => {
    if (L.some((b) => !String(b.text).trim())) return toast("⚠️ У кожної кнопки має бути текст");
    onSave(menu);
  };
  return (
    <>
      <KModal title="Меню бота" onSave={save} onClose={onClose}>
        <label htmlFor="m-msg">Текст привітання (/start)</label>
        <textarea id="m-msg" style={{ minHeight: 130 }} value={menu.text} onChange={(e) => setMenu({ ...menu, text: e.target.value })} />
        <div className="hint">Можна &lt;b&gt;жирний&lt;/b&gt;, &lt;i&gt;курсив&lt;/i&gt;, &lt;u&gt;підкреслений&lt;/u&gt;.</div>
        <label htmlFor="m-effect">Анімація при /start</label>
        <select id="m-effect" className="mselect" value={menu.effect} onChange={(e) => setMenu({ ...menu, effect: e.target.value })}>
          {EFFECTS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
        </select>
        <label>Кнопки</label>
        <div>
          {L.map((b, i) => (
            <MenuRow key={i} b={b} i={i} n={L.length}
              onChange={(nb) => setButtons(L.map((x, k) => (k === i ? nb : x)))}
              onMove={(k, d) => { const next = L.slice(); [next[k], next[k + d]] = [next[k + d], next[k]]; setButtons(next); }}
              onDelete={(k) => { if (L.length < 2) return toast("Має лишитись хоча б одна кнопка"); setButtons(L.filter((_, x) => x !== k)); }}
              onIcon={setPick} />
          ))}
        </div>
        <div className="addrow">
          <button type="button" onClick={() => setButtons([...L, { text: "", kind: "tab", value: "", same: false }])}>＋ Додати кнопку</button>
          <button type="button" onClick={() => {
            if (!confirm("Повернути початковий текст і кнопки?")) return;
            setMenu({ text: settings.defText, effect: "5104841245755180586", buttons: settings.defButtons.map((b) => ({ ...b })) });
          }}>↺ Як було спочатку</button>
        </div>
        <label>Як виглядатиме в боті</label>
        <div className="mprev">
          <div className="t" dangerouslySetInnerHTML={safeHtml(menu.text)} />
          {rows.map((r, k) => (
            <div className="rw" key={k}>
              {r.map((b, j) => <span key={j} className={b.color || ""}>{b.icon && <EmojiAnim id={b.icon} tag="i" fallback="" />}{b.text || "…"}</span>)}
            </div>
          ))}
        </div>
      </KModal>
      {pick >= 0 && (
        <EmojiPicker current={L[pick]?.icon || ""} onClose={() => setPick(-1)}
          onPick={(id) => { setButtons(L.map((x, k) => (k === pick ? { ...x, icon: id } : x))); setPick(-1); }} />
      )}
    </>
  );
}
