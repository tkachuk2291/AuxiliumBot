import { D } from "../content";
import { tme } from "../lib/tg";

export default function Rules({ group, go }) {
  const r = D.rules;
  return (
    <section className="page on" id="p-rules">
      <div className="rules-hero reveal">
        <div className="eyebrow">✦ Правила чату ✦</div>
        <h2 className="serif">Правила чату Auxilium</h2>
        <p>Ми — спільнота взаємодопомоги. Щоб у чаті було корисно й безпечно для всіх, діють прості правила.</p>
      </div>
      <div className="head"><div><h2 className="serif">Заборонено</h2></div></div>
      <div className="rules-grid">
        {r.banned.map((x, i) => <div key={x} className="rule reveal"><b className="serif">{i + 1}</b><span>{x}</span></div>)}
      </div>
      <div className="adcard reveal">
        <div className="adcard-head">
          <span className="ad-ico">📣</span>
          <div><h3 className="serif">Реклама в чаті — платно</h3><p>Хочеш рекламуватися в Auxilium? Лише за погодженням з адміністрацією.</p></div>
        </div>
        <div className="ad-points">{r.ads.map((x) => <div key={x} className="ad-point">{x}</div>)}</div>
        <a className="btn gold" href="#services" onClick={go("services")}>Дивитись умови співпраці</a>
      </div>
      <div className="contact reveal">
        <h3 className="serif">Залишились питання?</h3>
        <p>Пиши адмінам напряму або стеж за нами в соцмережах.</p>
        <div className="contact-grid">
          {D.admins.map((a) => (
            <a key={a.handle} className="ccard" href={tme(a.handle)}><i>{a.name[0]}</i><div><b>{a.name} · адмін</b><small>@{a.handle}</small></div></a>
          ))}
          <a className="ccard" href={group}><i>✈</i><div><b>Група в Telegram</b><small>Приєднатися до спільноти</small></div></a>
          <a className="ccard" href={D.instagram}><i>◎</i><div><b>Instagram</b><small>Ми в Instagram</small></div></a>
        </div>
      </div>
    </section>
  );
}
