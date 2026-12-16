import { INIT } from "./tg";

let SESS = "";
try { SESS = localStorage.getItem("aux_admin") || ""; } catch (e) { SESS = ""; }

export const getSession = () => SESS;

export function setSession(token) {
  SESS = token || "";
  try {
    if (SESS) localStorage.setItem("aux_admin", SESS);
    else localStorage.removeItem("aux_admin");
  } catch (e) {}
}

export function papi(path, opts = {}) {
  const headers = Object.assign({ "X-Init-Data": INIT }, SESS ? { "X-Session": SESS } : {}, opts.headers || {});
  return fetch(path, { ...opts, headers }).then(async (r) => {
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.error || "Помилка " + r.status);
    return d;
  });
}

export const pjson = (path, method, body) =>
  papi(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export function toast(text, ms = 3500) {
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = text;
  document.body.appendChild(el);
  requestAnimationFrame(() => el.classList.add("on"));
  setTimeout(() => { el.classList.remove("on"); setTimeout(() => el.remove(), 400); }, ms);
}
