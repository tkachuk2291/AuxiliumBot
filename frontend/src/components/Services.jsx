import { D } from "../content";
import { tme } from "../lib/tg";

const money = (n) => Number(n).toLocaleString("uk-UA");
const today = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
const promoOn = (p) => p.old > p.price && (!p.until || p.until >= today());
const months = (n) => (n % 12 === 0 ? (n === 12 ? "рік" : n / 12 + (n / 12 < 5 ? " роки" : " років")) : n === 6 ? "пів року" : n + (n === 1 ? " місяць" : n < 5 ? " місяці" : " місяців"));
const ICONS = ["⚡️", "🚀", "📌", "🤝"];

function Plan({ p, i, count, onEdit, onDelete, onMove }) {
  const on = promoOn(p), price = on || !p.old ? p.price : Math.max(p.price, p.old);
  const pct = on ? Math.round((1 - p.price / p.old) * 100) : 0;
  const perMonth = Math.round(price / p.months), perDay = Math.round(price / (p.months * 30.4));
  const until = on && p.until ? p.until.slice(8, 10) + "." + p.until.slice(5, 7) : "";
  const msg = encodeURIComponent(`Привіт! Хочу оформити «${p.title}» за ${money(price)} грн`);
  return (
    <div className={"plan-card" + (p.hit ? " hit" : "")}>
      {(on || p.hit) && (
        <div className="tags">
          {on && <span className="tag promo">🔥 {p.promo || "Акція"} −{pct}%</span>}
          {p.hit && <span className="tag best">★ Найвигідніше</span>}
        </div>
      )}
      <h4>{p.title}</h4>
      <div className="was">{on && <><s>{money(p.old)} грн</s><span className="save">економія {money(p.old - p.price)}</span></>}</div>
      <div className="big"><span>{money(price)}</span></div>
      <div className="unit">грн / {months(p.months)}</div>
      <div className="day">≈ {money(perMonth)} грн/міс · ≈ {perDay} грн/день</div>
      {until && <div className="until">⏳ Акція діє до {until}</div>}
      {p.note && <div className="note">{p.note}</div>}
      <a className="btn gold" href={`${tme(D.admins[0].handle)}?text=${msg}`}>Оформити</a>
      <div className="kadm">
        <button className="btn ghost sm" disabled={!i} onClick={() => onMove(i, -1)}>↑</button>
        <button className="btn ghost sm" disabled={i >= count - 1} onClick={() => onMove(i, 1)}>↓</button>
        <button className="btn ghost sm" onClick={() => onEdit(i)}>✎ Змінити</button>
        <button className="btn ghost sm" onClick={() => onDelete(i)}>🗑</button>
      </div>
    </div>
  );
}

export default function Services({ settings, owner, editing, setEditing, onPlan, onDeletePlan, onMovePlan, onGroup }) {
  const s = D.services, m = s.membership;
  const packages = settings.packages || [];
  return (
    <section className="page on" id="p-services">
      <div className="member reveal">
        <div className="kicker">✦ Обери свій термін ✦</div>
        <h3 className="serif">{m.title}</h3>
        <div className="plans">
          {packages.length ? packages.map((p, i) => (
            <Plan key={p.id || i} p={p} i={i} count={packages.length} onEdit={onPlan} onDelete={onDeletePlan} onMove={onMovePlan} />
          )) : <div className="pempty">Пакетів поки немає</div>}
        </div>
        <div className="row" style={{ marginTop: 18 }}>
          <a className="btn ghost" href="#perks" onClick={(e) => { e.preventDefault(); document.getElementById("perks").scrollIntoView({ behavior: "smooth", block: "start" }); }}>Що входить ↓</a>
        </div>
        {owner && (
          <div className="kbar">
            <button className={"btn sm " + (editing ? "gold" : "ghost")} onClick={() => setEditing(!editing)}>{editing ? "✓ Готово" : "✎ Режим редагування"}</button>
            <button className="btn ghost sm ed" onClick={() => onPlan(-1)}>＋ Додати пакет</button>
            <button className="btn ghost sm ed" onClick={onGroup}>🔗 Посилання на групу</button>
          </div>
        )}
      </div>
      <div className="head"><div><h2 className="serif">Що входить</h2><p>Все, що потрібно, щоб тебе знаходили й обирали.</p></div></div>
      <div className="perks" id="perks">
        {m.perks.map((p) => <div key={p.title} className="perk reveal"><i>{p.icon}</i><div><h4>{p.title}</h4><p>{p.text}</p></div></div>)}
      </div>
      <div className="twocol">
        <div>
          <div className="head" style={{ marginTop: 30 }}><div><h2 className="serif">Умови</h2></div></div>
          <div className="terms">{m.terms.map((t) => <div key={t} className="term reveal">{t}</div>)}</div>
        </div>
        <div>
          <div className="head" style={{ marginTop: 30 }}><div><h2 className="serif">Як стати автором</h2></div></div>
          <div className="steps">{m.steps.map((t, i) => <div key={t} className="stp reveal"><b>{i + 1}</b><span>{t}</span></div>)}</div>
          <a className="btn gold" style={{ width: "100%", marginTop: 16 }} href={tme(D.admins[0].handle)}>Написати адміну й почати</a>
        </div>
      </div>
      <div className="head"><div><h2 className="serif">Комерційна реклама</h2><p>{s.commercial}</p></div></div>
      <div className="opts">{s.options.map((o, i) => <div key={o} className="opt reveal"><i>{ICONS[i % ICONS.length]}</i><span>{o}</span></div>)}</div>
      <div className="people">
        {D.admins.map((a) => <a key={a.handle} className="btn ghost sm" href={tme(a.handle)}>✉️ {a.name} · @{a.handle}</a>)}
      </div>
    </section>
  );
}
