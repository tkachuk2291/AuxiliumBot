import { INIT, tg } from "./tg";
import { getSession } from "./api";

const queue = [];
const started = Date.now();
const sid = Math.random().toString(36).slice(2) + Date.now().toString(36);
let vid = "";
try {
  vid = localStorage.getItem("aux_vid") || "";
  if (!vid) { vid = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem("aux_vid", vid); }
} catch (e) { vid = "nostore-" + Math.random().toString(36).slice(2); }

function flush() {
  if (!queue.length) return;
  const body = JSON.stringify({ vid, sid, src: INIT ? "miniapp" : "site", init: INIT, sess: getSession(), events: queue.splice(0, 25) });
  if (!(navigator.sendBeacon && navigator.sendBeacon("api/t", body))) fetch("api/t", { method: "POST", body, keepalive: true }).catch(() => {});
  if (queue.length) flush();
}

export const track = (event, target = "", extra = {}) => queue.push({ event, target: String(target).slice(0, 200), extra });

export function startTracking(startPage, params, authorAt) {
  setInterval(flush, 2500);
  addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { queue.push({ event: "leave", extra: { sec: Math.round((Date.now() - started) / 1000) } }); flush(); }
  });
  const ua = navigator.userAgent;
  const device = /iPhone|iPad|iPod/.test(ua) ? "iOS" : /Android/.test(ua) ? "Android" : /Windows|Macintosh|Linux|CrOS/.test(ua) ? "Компʼютер" : "Інше";
  queue.push({ event: "visit", target: startPage, extra: {
    device, platform: tg?.platform || "", ref: document.referrer || "", lang: navigator.language || "", w: screen.width,
    utm: params.get("utm_source") || params.get("from") || "", start: tg?.initDataUnsafe?.start_param || "", q: params.get("q") || "" } });
  document.addEventListener("click", (e) => {
    const t = e.target;
    if (t.closest("#fclear")) return track("click", "Очистити фільтри");
    const more = t.closest(".card .more");
    if (more) {
      const card = more.closest(".card");
      if (card.classList.contains("open")) return;
      const a = authorAt(+card.dataset.i);
      return track("more", a ? "@" + a.handle : "");
    }
    const link = t.closest("a[href]");
    if (!link) return;
    const href = link.getAttribute("href") || "";
    const label = ((link.querySelector(".long") || link).textContent || "").replace(/\s+/g, " ").trim().slice(0, 60);
    const card = link.closest(".card"), pcard = link.closest(".pcard");
    if (card) { const a = authorAt(+card.dataset.i); return track("write", a ? "@" + a.handle : href, { how: link.classList.contains("h") ? "нік" : "кнопка" }); }
    if (pcard) return track("partner", pcard.querySelector("h3")?.childNodes[0]?.textContent.trim() || href, { label, href });
    if (href.startsWith("#")) return;
    if (/^https?:|^tg:/.test(href)) {
      return track("click", label || href, { href, place: link.closest("header") ? "шапка" : link.closest("footer") ? "футер" : link.closest("section")?.id || "" });
    }
  }, true);
}
