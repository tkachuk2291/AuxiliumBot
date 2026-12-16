import { useEffect, useMemo, useState } from "react";
import { expand, Hl, LinkText, matches, norm } from "../lib/search";
import { track } from "../lib/track";

export const pTitle = (p) => (p.blocks || []).find((b) => b.type === "title" && b.value)?.value || "";

function hay(p) {
  return norm((p.blocks || []).map((b) => (b.type === "button" ? b.value?.text : Array.isArray(b.value) ? b.value.join(" ")
    : typeof b.value === "string" && b.type !== "image" ? b.value : "")).join(" "));
}

function Block({ b, terms, isFirstImage }) {
  const v = b.value;
  if (b.type === "image") return v && !isFirstImage ? <div className="pimg2"><img src={v} alt="" loading="lazy" /></div> : null;
  if (b.type === "text") return v ? <div className="ptext">{terms.length ? <Hl text={v} terms={terms} /> : <LinkText text={v} />}</div> : null;
  if (b.type === "list") {
    const items = String(v || "").split("\n").map((s) => s.replace(/^[\s•\-–✦*]+/, "").trim()).filter(Boolean);
    if (!items.length) return null;
    return (
      <div>
        {b.label && b.label !== "Список" && <div className="plabel">{b.label}</div>}
        <ul className="plist">{items.map((it, k) => <li key={k}><Hl text={it} terms={terms} /></li>)}</ul>
      </div>
    );
  }
  if (b.type === "price") return v ? <div className="pprice"><Hl text={v} terms={terms} /></div> : null;
  if (b.type === "tags") return (v || []).length ? <div className="tags">{v.map((t) => <span key={t} className="tag"><Hl text={t} terms={terms} /></span>)}</div> : null;
  if (b.type === "button") return v?.link ? <div className="pacts"><a className="btn gold" href={v.link}>{v.text || "Детальніше"}</a></div> : null;
  return null;
}

function PartnerCard({ p, i, count, terms, owner, onEdit, onDelete, onMove }) {
  const blocks = p.blocks || [];
  const firstImg = blocks.find((b) => b.type === "image" && b.value);
  const ad = blocks.some((b) => b.type === "ad" && b.value);
  return (
    <article className="pcard">
      {firstImg && <div className="pimg"><img src={firstImg.value} alt="" loading="lazy" /></div>}
      <div className="pbody">
        <h3 className="serif"><Hl text={pTitle(p)} terms={terms} /> {ad && <span className="adlabel">Реклама</span>}</h3>
        {blocks.filter((b) => b.type !== "title" && b.type !== "ad").map((b, k) => <Block key={k} b={b} terms={terms} isFirstImage={b === firstImg} />)}
      </div>
      {owner && (
        <div className="powner">
          <button className="btn ghost sm" disabled={i === 0} onClick={() => onMove(p.id, "up")}>↑</button>
          <button className="btn ghost sm" disabled={i === count - 1} onClick={() => onMove(p.id, "down")}>↓</button>
          <button className="btn ghost sm" onClick={() => onEdit(p)}>Редагувати</button>
          <button className="btn ghost sm" onClick={() => onDelete(p)}>Видалити</button>
        </div>
      )}
    </article>
  );
}

export default function Partners({ partners, owner, onAdd, onEdit, onDelete, onMove }) {
  const [q, setQ] = useState("");
  const terms = useMemo(() => (q.trim() ? expand(q.trim()) : []), [q]);
  const list = useMemo(() => partners.map((p, i) => ({ p, i, hay: hay(p) })).filter((x) => matches(x.hay, terms)), [partners, terms]);
  useEffect(() => {
    const t = setTimeout(() => { if (q.trim().length >= 2) track("search", q.trim(), { found: String(list.length), where: "partners" }); }, 1500);
    return () => clearTimeout(t);
  }, [q]);
  return (
    <section className="page on" id="p-partners">
      <div className="rules-hero reveal">
        <div className="eyebrow">✦ Партнери ✦</div>
        <h2 className="serif">Партнери Auxilium</h2>
        <p>Перевірені сервіси та пропозиції, яким ми довіряємо.</p>
      </div>
      <div className="search" style={{ marginTop: 18 }}>
        <label className="field">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
          <input id="pq" type="search" placeholder="Пошук серед партнерів" autoComplete="off" enterKeyHint="search" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="clear" aria-label="Очистити" style={{ display: q ? "block" : "none" }} onClick={(e) => { e.preventDefault(); setQ(""); }}>×</button>
        </label>
        <div className="count">{q ? `Знайдено: ${list.length} з ${partners.length}` : partners.length ? `Партнерів: ${partners.length}` : ""}</div>
      </div>
      {owner && <div className="padmin" style={{ marginTop: 12 }}><button className="btn gold" onClick={onAdd}>＋ Додати партнера</button></div>}
      <div className="pgrid">
        {!partners.length ? (
          <div className="pempty" style={{ gridColumn: "1/-1" }}>
            <b style={{ display: "block", color: "var(--text)", fontSize: 18, marginBottom: 6 }}>Скоро тут з'являться партнери ✦</b>
            {owner ? "Натисни «Додати партнера», щоб створити першу картку." : ""}
          </div>
        ) : list.length ? list.map((x) => (
          <PartnerCard key={x.p.id} p={x.p} i={x.i} count={partners.length} terms={terms} owner={owner} onEdit={onEdit} onDelete={onDelete} onMove={onMove} />
        )) : <div className="pempty" style={{ gridColumn: "1/-1" }}>Нічого не знайшли за запитом «{q}»</div>}
      </div>
    </section>
  );
}
