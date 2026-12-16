import { useEffect, useRef, useState } from "react";
import { papi } from "../lib/api";

let LIB = null;
const DATA = {};

function loadScript(src) {
  return new Promise((ok, no) => { const t = document.createElement("script"); t.src = src; t.onload = ok; t.onerror = no; document.head.appendChild(t); });
}

export async function emojiLib() {
  if (LIB) return LIB;
  const [d] = await Promise.all([
    papi("api/emoji"),
    window.lottie ? 0 : loadScript("https://cdnjs.cloudflare.com/ajax/libs/lottie-web/5.12.2/lottie_light.min.js").catch(() => 0),
  ]);
  LIB = d.items || [];
  return LIB;
}

const animationData = (e) => {
  if (!DATA[e.id]) DATA[e.id] = fetch(e.file).then((r) => r.body.pipeThrough(new DecompressionStream("gzip"))).then((b) => new Response(b).json());
  return DATA[e.id];
};

export function useEmojiLib(needed) {
  const [ready, setReady] = useState(Boolean(LIB));
  useEffect(() => {
    if (!needed || LIB) return undefined;
    let alive = true;
    emojiLib().then(() => alive && setReady(true)).catch(() => {});
    return () => { alive = false; };
  }, [needed]);
  return ready;
}

export function EmojiAnim({ id, className = "eani", tag: Tag = "span", fallback = "✨" }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current;
    const e = (LIB || []).find((x) => x.id === id);
    if (!el) return undefined;
    if (!e) { el.textContent = fallback; return undefined; }
    if (e.file.endsWith(".webm")) {
      el.innerHTML = `<video src="${e.file}" autoplay loop muted playsinline style="width:100%;height:100%"></video>`;
      return undefined;
    }
    if (!e.file.endsWith(".tgs") || !window.lottie || !window.DecompressionStream) { el.textContent = e.emoji || fallback; return undefined; }
    let anim = null, alive = true;
    animationData(e).then((data) => {
      if (!alive) return;
      el.innerHTML = "";
      anim = window.lottie.loadAnimation({ container: el, renderer: "svg", loop: true, autoplay: true, animationData: data });
    }).catch(() => { if (alive) el.textContent = e.emoji || fallback; });
    return () => { alive = false; anim?.destroy(); };
  }, [id, LIB]);
  return <Tag className={className} ref={ref} />;
}

function LazyEmoji({ e, root }) {
  const ref = useRef(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const io = new IntersectionObserver((es) => { if (es.some((x) => x.isIntersecting)) { setVisible(true); io.disconnect(); } }, { root: root.current });
    if (ref.current) io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  return <div ref={ref}>{visible ? <EmojiAnim id={e.id} tag="div" className="" fallback={e.emoji} /> : e.emoji}</div>;
}

export function EmojiPicker({ current, onPick, onClose }) {
  const sheet = useRef(null);
  const [items, setItems] = useState(LIB);
  useEffect(() => {
    let alive = true;
    emojiLib().then((x) => alive && setItems(x)).catch(() => alive && setItems(false));
    return () => { alive = false; };
  }, []);
  return (
    <div className="modal on" style={{ zIndex: 60 }} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className="sheet" ref={sheet}>
        <h3 className="serif">Анімація кнопки</h3>
        <div className="hint" style={{ marginTop: 0 }}>Живий premium-емодзі перед текстом кнопки. Свої емодзі: надішли їх боту в особисті — зʼявляться тут першими.</div>
        <div className="egrid">
          {items == null && <div className="spin" />}
          {items === false && "Не вдалося завантажити бібліотеку"}
          {items && (
            <>
              <button className={"ecell" + (current ? "" : " on")} onClick={() => onPick("")}>Без</button>
              {items.map((e) => (
                <button key={e.id} className={"ecell" + (current === e.id ? " on" : "")} title={e.emoji} onClick={() => onPick(e.id)}>
                  <LazyEmoji e={e} root={sheet} />
                </button>
              ))}
            </>
          )}
        </div>
        <div className="row2"><button className="btn ghost" onClick={onClose}>Закрити</button></div>
      </div>
    </div>
  );
}
