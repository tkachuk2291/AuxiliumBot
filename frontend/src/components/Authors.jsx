import { useEffect, useMemo, useRef, useState } from "react";
import { D } from "../content";
import { expand, Hl, matches, norm } from "../lib/search";
import { tme } from "../lib/tg";
import { track } from "../lib/track";

const TOP = ["Курсові", "Дипломні", "Магістерські", "Вища математика", "Право", "Економіка", "Маркетинг", "Менеджмент", "Англійська", "Іноземні мови",
  "Бухоблік", "IT", "Реферати", "Есе", "Презентації", "Звіти з практики", "Медицина", "Психологія", "Наукові статті"];

export function indexAuthors(list) {
  const authors = list.map((a, i) => {
    const text = [a.name, "@" + a.handle, a.handle, a.headline, ...(a.about || []), ...(a.sections || []).flatMap((s) => [s.title, s.text]),
      ...(a.tags || []), ...(a.badges || [])].join(" ");
    return { ...a, i, hay: norm(text) };
  });
  const tagCount = {};
  authors.forEach((a) => (a.tags || []).forEach((t) => { tagCount[t] = (tagCount[t] || 0) + 1; }));
  const chips = TOP.filter((t) => tagCount[t]).concat(Object.keys(tagCount).filter((t) => !TOP.includes(t) && tagCount[t] > 1));
  return { authors, tagCount, chips };
}

function Avatar({ a }) {
  if (a.img) return <div className="ava"><img src={a.img} alt="" loading="lazy" /></div>;
  const ini = (a.name || a.handle).replace(/[^A-Za-zА-Яа-яІіЇїЄєҐґ ]/g, "").split(" ").filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
  return <div className="ava">{ini || a.handle[0].toUpperCase()}</div>;
}

function AuthorCard({ a, terms, activeTag, pinned, total, owner, onTag, onEdit, onDelete, onMove }) {
  const [open, setOpen] = useState(false);
  return (
    <article className={"card" + (open ? " open" : "") + (a.i === pinned && activeTag ? " pinned" : "")} data-i={a.i}
      onPointerMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); e.currentTarget.style.setProperty("--mx", e.clientX - r.left + "px"); e.currentTarget.style.setProperty("--my", e.clientY - r.top + "px"); }}>
      <span className="num">{String(a.i + 1).padStart(2, "0")}</span>
      <div className="who">
        <Avatar a={a} />
        <div>
          <h3><Hl text={a.name} terms={terms} /> <span className="verified" title="Перевірений виконавець">✓</span></h3>
          <a className="h" href={tme(a.handle)}><Hl text={"@" + a.handle} terms={terms} /></a>
        </div>
      </div>
      <p className="headline"><Hl text={a.headline} terms={terms} /></p>
      <div className="badges">
        <span className="badge verified-badge">✓ Перевірений автор</span>
        {(a.badges || []).map((b) => <span key={b} className="badge">{b}</span>)}
      </div>
      <div className="tags">
        {(a.tags || []).map((t) => (
          <span key={t} className={"tag" + (activeTag === t ? " hit" : "")} data-tag={t} onClick={() => onTag(t, a.i)}><Hl text={t} terms={terms} /></span>
        ))}
      </div>
      <div className="about">
        {(a.about || []).map((p, k) => <p key={k}><Hl text={p} terms={terms} /></p>)}
        {(a.sections || []).map((s, k) => <div className="sec" key={k}><b>{s.title}</b><Hl text={s.text} terms={terms} /></div>)}
      </div>
      <button className="more" onClick={() => setOpen(!open)}>{open ? "Згорнути ↑" : "Детальніше ↓"}</button>
      <div className="acts"><a className="btn gold" href={tme(a.handle)}>Написати</a></div>
      {owner && (
        <div className="aowner">
          <button className="btn ghost sm" disabled={a.i === 0} onClick={() => onMove(a.i, -1)}>↑</button>
          <button className="btn ghost sm" disabled={a.i === total - 1} onClick={() => onMove(a.i, 1)}>↓</button>
          <button className="btn ghost sm" onClick={() => onEdit(a.i)}>Редагувати</button>
          <button className="btn ghost sm" onClick={() => onDelete(a.i)}>Видалити</button>
        </div>
      )}
    </article>
  );
}

export default function Authors({ list, owner, query, setQuery, activeTag, setActiveTag, go, onAdd, onEdit, onDelete, onMove }) {
  const { authors, tagCount, chips } = useMemo(() => indexAuthors(list), [list]);
  const [pinned, setPinned] = useState(-1);
  const gridRef = useRef(null);
  const searchRef = useRef(null);
  const terms = useMemo(() => (query.trim() ? expand(query.trim()) : []), [query]);
  const tag = activeTag && tagCount[activeTag] ? activeTag : null;

  const shown = useMemo(() => {
    const out = authors.filter((a) => (!tag || (a.tags || []).includes(tag)) && matches(a.hay, terms));
    const top = tag ? out.findIndex((a) => a.i === pinned) : -1;
    if (top > 0) out.unshift(...out.splice(top, 1));
    return out;
  }, [authors, tag, terms, pinned]);

  useEffect(() => {
    const cards = gridRef.current?.querySelectorAll(".card") || [];
    const timers = [...cards].map((c, i) => setTimeout(() => c.classList.add("in"), 40 * Math.min(i, 8)));
    return () => timers.forEach(clearTimeout);
  }, [shown]);

  useEffect(() => {
    const t = setTimeout(() => { if (query.trim().length >= 2) track("search", query.trim(), { found: String(shown.length), where: "authors" }); }, 1500);
    return () => clearTimeout(t);
  }, [query]);

  const toResults = () => requestAnimationFrame(() => {
    const first = gridRef.current?.querySelector(".card") || gridRef.current;
    const head = document.querySelector("header.top")?.offsetHeight || 0, bar = searchRef.current?.offsetHeight || 0;
    if (first) window.scrollTo({ top: Math.max(0, first.getBoundingClientRect().top + scrollY - head - bar - 20), behavior: "smooth" });
    document.querySelector("#chips .chip.on")?.scrollIntoView({ inline: "center", block: "nearest", behavior: "smooth" });
  });
  const pickTag = (t, from = -1) => {
    const next = tag === t ? null : t;
    setActiveTag(next);
    setPinned(next ? from : -1);
    if (next) track("filter", next);
    toResults();
  };
  const filtered = query.trim() || tag;

  return (
    <section className="page on" id="p-authors">
      <div className="hero">
        <div className="emblem reveal"><img src="img/f860e22e38d3a67aba683.jpg" alt="Auxilium" /></div>
        <div className="eyebrow reveal">✦ Спільнота взаємодопомоги ✦</div>
        <h1 className="serif reveal">Auxilium<br /><em>перевірені автори</em></h1>
        <p className="motto serif reveal">Si felix esse vis, esto</p>
        <p className="lead reveal">Курсові, дипломні, магістерські, вища математика, право, економіка, мови та IT — від авторів, яких ми перевірили особисто. Обирай свого і пиши напряму.</p>
        <div className="actions reveal">
          <a className="btn gold" href="#find" onClick={(e) => { e.preventDefault(); document.getElementById("find").scrollIntoView({ behavior: "smooth", block: "start" }); }}>Знайти автора</a>
          <a className="btn ghost" href="#services" onClick={go("services")}>Стати автором</a>
        </div>
        <div className="stats reveal">
          <div className="stat"><b data-to={authors.length}>0</b><span>перевірених авторів</span></div>
          <div className="stat"><b data-to={Object.keys(tagCount).length}>0</b><span>предметів і видів робіт</span></div>
          <div className="stat"><b>2020</b><span>рік заснування</span></div>
        </div>
      </div>

      <div className="head" id="find">
        <div><h2 className="serif">Наші перевірені виконавці</h2><p>Шукай за предметом, видом роботи, ім'ям чи ніком — як завгодно.</p></div>
      </div>
      <div className="search" ref={searchRef}>
        <label className="field">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <input id="q" type="search" placeholder="Наприклад: вишка, курсова з права, англійська, @dmitry_writer" autoComplete="off" enterKeyHint="search"
            value={query} onChange={(e) => setQuery(e.target.value)} />
          <button className="clear" aria-label="Очистити" style={{ display: query ? "block" : "none" }}
            onClick={(e) => { e.preventDefault(); setQuery(""); document.getElementById("q").focus(); }}>×</button>
        </label>
        <div className="chips" id="chips">
          {chips.map((t) => (
            <span key={t} className={"chip" + (tag === t ? " on" : "")} data-chip={t} onClick={() => pickTag(t)}>{t}<small>{tagCount[t]}</small></span>
          ))}
        </div>
        <div className="count">
          <span>{filtered ? `Знайдено: ${shown.length} з ${authors.length}` : `Усі ${authors.length} перевірених авторів`}</span>
          <button className="fclear" id="fclear" type="button" style={{ display: filtered ? "inline-flex" : "none" }}
            onClick={() => { setActiveTag(null); setPinned(-1); setQuery(""); toResults(); }}>✕ Очистити фільтри</button>
        </div>
      </div>
      {owner && <div className="padmin" style={{ marginTop: 12 }}><button className="btn gold" onClick={onAdd}>＋ Додати автора</button></div>}
      <div className="grid" ref={gridRef}>
        {shown.length ? shown.map((a) => (
          <AuthorCard key={a.handle + a.i} a={a} terms={terms} activeTag={tag} pinned={pinned} total={authors.length} owner={owner}
            onTag={pickTag} onEdit={onEdit} onDelete={onDelete} onMove={onMove} />
        )) : (
          <div className="empty" style={{ gridColumn: "1/-1" }}>
            <b>Нікого не знайшли 🤔</b>Спробуй інше слово або напиши адміну — підберемо автора під твоє завдання.<br /><br />
            <a className="btn gold" href={tme(D.admins[0].handle)}>Написати адміну</a>
          </div>
        )}
      </div>

      <div className="join reveal">
        <h3 className="serif">Знаєш предмет? Ставай автором</h3>
        <p>Місце в закріпленому списку перевірених виконавців, пости раз на три дні та потік студентів, яким потрібна саме твоя допомога.</p>
        <a className="btn gold" href="#services" onClick={go("services")}>Дивитись пакети</a>
      </div>
    </section>
  );
}
