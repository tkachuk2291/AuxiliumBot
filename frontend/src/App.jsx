import { useCallback, useEffect, useRef, useState } from "react";
import Authors from "./components/Authors";
import Partners, { pTitle } from "./components/Partners";
import Rules from "./components/Rules";
import Services from "./components/Services";
import { authorFields, authorFromFields, CardSheet, emptyValue, GroupSheet, MenuSheet, PARTNER_FIELDS, PlanSheet } from "./components/Sheets";
import { D } from "./content";
import { getSession, papi, pjson, setSession, toast } from "./lib/api";
import { haptic, INIT, tg } from "./lib/tg";
import { startTracking, track } from "./lib/track";

const PAGES = ["authors", "services", "partners", "rules"];
const params = new URLSearchParams(location.search);
const hashPage = () => location.hash.slice(1).split(/[#&=?]/)[0] || "authors";
const START = params.get("tab") || (tg?.initDataUnsafe?.start_param || "").replace("home", "") || hashPage();
const valid = (p) => (PAGES.includes(p) ? p : "authors");

const NAV = [
  ["authors", "Автори", <svg key="a" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20c.8-3.5 3.4-5.5 6.5-5.5s5.7 2 6.5 5.5" /><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.8c2 .7 3.2 2.4 3.6 5.2" /></svg>],
  ["services", "Співпраця", <svg key="s" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M12 2l2.6 5.6 6.1.7-4.5 4.2 1.2 6L12 15.6 6.6 18.5l1.2-6L3.3 8.3l6.1-.7z" /></svg>],
  ["partners", "Партнери", <svg key="p" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><rect x="3" y="6" width="18" height="14" rx="3" /><path d="M8 6V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v1M3 12h18" /></svg>],
  ["rules", "Правила", <svg key="r" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z" /><path d="m8.5 12 2.5 2.5 4.5-5" /></svg>],
];
const DESK = { authors: "Автори", services: "Співпраця й реклама", partners: "Партнери", rules: "Правила чату" };

function countUp() {
  document.querySelectorAll("[data-to]").forEach((el) => {
    const to = +el.dataset.to, start = performance.now();
    const step = (now) => { const k = Math.min(1, (now - start) / 1200); el.textContent = String(Math.round(to * (1 - Math.pow(1 - k, 3)))); if (k < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  });
}

export default function App() {
  const [page, setPage] = useState(valid(START));
  const [authors, setAuthors] = useState(D.authors);
  const [query, setQuery] = useState(params.get("q") || "");
  const [activeTag, setActiveTag] = useState((params.get("tag") || "").split(",").filter(Boolean)[0] || null);
  const [settings, setSettings] = useState({ group: D.channel, packages: D.services.packages || [], text: "", buttons: [], effect: "", defText: "", defButtons: [] });
  const [partners, setPartners] = useState([]);
  const [owner, setOwner] = useState(false);
  const [adminName, setAdminName] = useState("");
  const [session, setSess] = useState(getSession());
  const [editing, setEditing] = useState(false);
  const [modal, setModal] = useState(null);
  const authorsRef = useRef(authors);
  authorsRef.current = authors;

  const go = useCallback((p, push = true) => {
    const next = valid(p);
    track("page", next);
    setPage(next);
    if (push) history.replaceState(null, "", "#" + next);
    window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
    haptic("select");
  }, []);
  const goLink = (p) => (e) => { e.preventDefault(); go(p); };

  useEffect(() => {
    startTracking(START, params, (i) => authorsRef.current[i]);
    papi("api/authors").then((r) => { if (Array.isArray(r.items)) setAuthors(r.items); }).catch(() => {});
    papi("api/settings").then((d) => setSettings((s) => ({ ...s, ...d }))).catch(() => {});
    (async () => {
      const code = params.get("login");
      if (code) {
        params.delete("login");
        history.replaceState(null, "", (params.toString() ? "?" + params : location.pathname) + location.hash);
        try {
          const r = await pjson("api/login/redeem", "POST", { code });
          setSession(r.token); setSess(r.token); setAdminName(r.name || "");
          toast("✅ Ви увійшли як адмін");
        } catch (e) { toast("⚠️ " + e.message, 6000); }
      }
      if (INIT || getSession()) {
        try {
          const me = await papi("api/partners/me");
          setOwner(me.owner); setAdminName(me.name || "");
          if (!me.owner && getSession()) { setSession(""); setSess(""); }
        } catch (e) { setOwner(false); }
      }
    })();
    const onHash = () => go(hashPage(), false);
    addEventListener("hashchange", onHash);
    if (params.get("tab")) history.replaceState(null, "", location.pathname + location.search.replace(/([?&])tab=[^&]*&?/, "$1").replace(/[?&]$/, "") + "#" + valid(START));
    return () => removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    const p = new URLSearchParams();
    if (query.trim()) p.set("q", query.trim());
    if (activeTag) p.set("tag", activeTag);
    history.replaceState(null, "", (p.toString() ? "?" + p : location.pathname) + location.hash);
  }, [query, activeTag]);

  useEffect(() => { if (page === "partners") papi("api/partners").then((r) => setPartners(r.items || [])).catch(() => setPartners([])); }, [page]);
  useEffect(() => { document.body.classList.toggle("is-admin", owner); if (!owner) setEditing(false); }, [owner]);
  useEffect(() => { document.body.classList.toggle("plans-edit", editing); }, [editing]);
  useEffect(() => {
    const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.12 });
    document.querySelectorAll(".reveal:not(.in)").forEach((el) => io.observe(el));
    if (page === "authors") countUp();
    return () => io.disconnect();
  }, [page, authors.length, settings.packages]);

  const saveAuthors = async (list, action) => {
    const r = await pjson("api/authors", "POST", { items: list, action });
    setAuthors(r.items);
    haptic("success");
  };
  const plain = () => authors.map((a) => JSON.parse(JSON.stringify(a)));
  const saveSettings = async (body, ok) => {
    try { const d = await pjson("api/settings", "POST", body); setSettings((s) => ({ ...s, ...d })); toast(ok); return true; }
    catch (e) { toast("⚠️ " + e.message); return false; }
  };
  const reloadPartners = async () => { const r = await papi("api/partners"); setPartners(r.items || []); };

  const authorHandlers = {
    onAdd: () => setModal({ kind: "author", index: -1 }),
    onEdit: (i) => setModal({ kind: "author", index: i }),
    onDelete: async (i) => {
      if (!confirm(`Видалити картку «${authors[i]?.name}»?`)) return;
      const list = plain(); list.splice(i, 1);
      try { await saveAuthors(list, "delete"); } catch (e) { alert(e.message); }
    },
    onMove: async (i, d) => {
      const list = plain(), j = i + d;
      if (j < 0 || j >= list.length) return;
      [list[i], list[j]] = [list[j], list[i]];
      try { await saveAuthors(list, "move"); } catch (e) { alert(e.message); }
    },
  };
  const partnerHandlers = {
    onAdd: () => setModal({ kind: "partner", partner: null }),
    onEdit: (p) => setModal({ kind: "partner", partner: p }),
    onDelete: async (p) => {
      if (!confirm(`Видалити «${pTitle(p) || "партнера"}»?`)) return;
      try { await papi("api/partners/" + p.id, { method: "DELETE" }); await reloadPartners(); } catch (e) { alert(e.message); }
    },
    onMove: async (id, dir) => {
      try { await pjson("api/partners/move", "POST", { id, dir }); await reloadPartners(); } catch (e) { alert(e.message); }
    },
  };
  const planHandlers = {
    onPlan: (i) => setModal({ kind: "plan", index: i }),
    onDeletePlan: (i) => {
      const list = settings.packages.slice();
      if (!confirm(`Видалити пакет «${list[i].title}»?`)) return;
      list.splice(i, 1); saveSettings({ packages: list }, "Пакет видалено");
    },
    onMovePlan: (i, d) => {
      const list = settings.packages.slice(), j = i + d;
      [list[i], list[j]] = [list[j], list[i]];
      saveSettings({ packages: list }, "✓ Порядок змінено");
    },
    onGroup: () => setModal({ kind: "group" }),
  };

  const logout = async () => {
    if (!confirm("Вийти з режиму адміна на цьому пристрої?")) return;
    try { await papi("api/logout", { method: "POST" }); } catch (e) { setOwner(false); }
    setSession(""); setSess(""); setAdminName(""); setOwner(false);
  };

  const close = () => setModal(null);
  let sheet = null;
  if (modal?.kind === "author") {
    const a = modal.index >= 0 ? authors[modal.index] : { name: "", handle: "", img: "", headline: "", about: [], sections: [], tags: [], badges: [] };
    sheet = (
      <CardSheet title={modal.index >= 0 ? "Редагувати автора" : "Новий автор"} initial={authorFields(a)} onClose={close}
        onSave={async (fields) => {
          const next = authorFromFields(fields);
          if (!next.name) throw new Error("Вкажи ім'я автора");
          if (!/^[A-Za-z0-9_]{3,40}$/.test(next.handle)) throw new Error("Нік у Telegram — латиниця, цифри й _, напр. @username");
          const list = plain();
          if (modal.index >= 0) list[modal.index] = next; else list.push(next);
          await saveAuthors(list, modal.index >= 0 ? "edit" : "add");
          close();
        }} />
    );
  } else if (modal?.kind === "partner") {
    const source = modal.partner ? modal.partner.blocks : PARTNER_FIELDS.map((b) => ({ ...b, value: emptyValue(b.type) }));
    sheet = (
      <CardSheet title={modal.partner ? "Редагувати партнера" : "Новий партнер"} onClose={close}
        initial={source.map((b) => ({ type: b.type, label: b.label, value: JSON.parse(JSON.stringify(b.value ?? "")) }))}
        onSave={async (blocks) => {
          if (!blocks.some((b) => b.type === "title" && String(b.value).trim())) throw new Error("Заповни назву партнера");
          await pjson("api/partners", "POST", { id: modal.partner?.id || null, blocks });
          close(); haptic("success"); await reloadPartners();
        }} />
    );
  } else if (modal?.kind === "plan") {
    sheet = (
      <PlanSheet plan={modal.index >= 0 ? settings.packages[modal.index] : null} onClose={close}
        onSave={async (p) => {
          const list = settings.packages.slice();
          if (modal.index >= 0) list[modal.index] = { ...list[modal.index], ...p }; else list.push(p);
          if (await saveSettings({ packages: list }, "✓ Пакет збережено")) close();
        }} />
    );
  } else if (modal?.kind === "group") {
    sheet = <GroupSheet group={settings.group} onClose={close} onSave={async (group) => { if (await saveSettings({ group }, "✓ Посилання збережено")) close(); }} />;
  } else if (modal?.kind === "menu") {
    sheet = <MenuSheet settings={settings} onClose={close} onSave={async (m) => { if (await saveSettings(m, "✓ Меню бота збережено — перевір /start")) close(); }} />;
  }

  return (
    <>
      <div className="aurora" /><div className="grain" />
      <header className="top">
        <div className="wrap">
          <a className="logo" href="#authors" onClick={goLink("authors")}><img src="img/f860e22e38d3a67aba683.jpg" alt="" /><span>Auxilium</span></a>
          <div className="desk-nav">
            {PAGES.map((p) => <a key={p} href={"#" + p} className={page === p ? "on" : ""} onClick={goLink(p)}>{DESK[p]}</a>)}
          </div>
          <a className="btn gold sm cta" href={settings.group}><span className="long">Приєднатися до групи</span><span className="short">Приєднатися</span></a>
        </div>
      </header>

      <main className="wrap">
        {page === "authors" && <Authors list={authors} owner={owner} query={query} setQuery={setQuery} activeTag={activeTag} setActiveTag={setActiveTag} go={goLink} {...authorHandlers} />}
        {page === "services" && <Services settings={settings} owner={owner} editing={editing} setEditing={setEditing} {...planHandlers} />}
        {page === "partners" && <Partners partners={partners} owner={owner} {...partnerHandlers} />}
        {page === "rules" && <Rules group={settings.group} go={goLink} />}
      </main>

      {sheet}
      <div className="wrap botadm"><button className="btn ghost" onClick={() => setModal({ kind: "menu" })}>🤖 Меню бота: текст і кнопки</button></div>
      <div className="admin-entry wrap">
        {owner && session && (
          <>👑 Ви увійшли як адмін{adminName && <> · <span className="who">{adminName}</span></>} · <button type="button" onClick={logout}>Вийти</button></>
        )}
      </div>

      <footer>
        <div className="wrap">
          <div><span className="serif" style={{ fontSize: 18, color: "var(--text)" }}>Auxilium</span> · спільнота взаємодопомоги · <i className="serif">Si felix esse vis, esto</i></div>
          <div className="links">
            <a className="foot-link" href="#authors" onClick={goLink("authors")}>Автори</a>
            <a className="foot-link" href="#services" onClick={goLink("services")}>Співпраця</a>
            <a className="foot-link" href="#rules" onClick={goLink("rules")}>Правила</a>
          </div>
        </div>
      </footer>

      <nav className="tabs">
        {NAV.map(([p, label, icon]) => <a key={p} href={"#" + p} className={page === p ? "on" : ""} onClick={goLink(p)}>{icon}{label}</a>)}
      </nav>
    </>
  );
}
