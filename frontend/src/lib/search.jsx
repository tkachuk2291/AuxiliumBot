export const norm = (s) =>
  String(s).toLowerCase().replace(/ё/g, "е").replace(/[іїыиєэ]/g, "и").replace(/[ʼ'’`]/g, "").replace(/[^a-zа-я0-9@+#]+/g, " ").trim();

const SYN = {
  "вишка": "вища математика", "вышка": "вища математика", "матан": "вища математика", "математика": "математика",
  "англ": "англійська", "english": "англійська", "инглиш": "англійська", "немецк": "німецька", "испанск": "іспанська", "французск": "французька",
  "айти": "it", "ит": "it", "програм": "it python javascript", "прог": "it python", "джава": "javascript", "питон": "python",
  "юрид": "право юридичні", "юрист": "право", "права": "право", "праву": "право", "правом": "право", "правознав": "право", "бух": "бухоблік", "экономик": "економіка", "маркет": "маркетинг",
  "диплом": "дипломні", "курсач": "курсові", "курсов": "курсові", "магистерск": "магістерські", "реферат": "реферати",
  "презентац": "презентації", "эссе": "есе", "практик": "звіти з практики", "медицин": "медицина", "психолог": "психологія",
  "философ": "філософія", "истори": "історія", "химия": "хімія", "статистик": "статистика", "аудит": "аудит", "налог": "податковий облік",
};
const STOP = new Set(["з", "із", "зі", "по", "на", "в", "у", "и", "і", "та", "для", "с", "со", "до", "от", "від"]);

export function expand(q) {
  const words = norm(q).split(" ").filter((w) => w.length >= 2 && !STOP.has(w));
  return words.map((w) => {
    const variants = [w];
    for (const [k, v] of Object.entries(SYN)) if (w.startsWith(norm(k)) || (norm(k).startsWith(w) && w.length >= 3)) variants.push(...norm(v).split(" "));
    return [...new Set(variants)].map((v) => (v.length > 5 ? v.slice(0, Math.max(5, v.length - 2)) : v));
  });
}

export const matches = (hay, terms) => terms.every((variants) => variants.some((v) => hay.includes(v)));

const LETTERS = { "и": "[іїыиєэи]", "е": "[еёє]" };

function termRegex(terms) {
  const parts = terms.flat().filter((t) => t.length >= 2).sort((a, b) => b.length - a.length);
  if (!parts.length) return null;
  const body = parts.map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").split("").map((c) => LETTERS[c] || c).join("")).join("|");
  return new RegExp("(" + body + ")", "gi");
}

export function Hl({ text, terms }) {
  const value = String(text ?? "");
  const re = terms && terms.length ? termRegex(terms) : null;
  if (!re) return value;
  return value.split(re).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part));
}

export function LinkText({ text }) {
  const parts = String(text ?? "").split(/(https?:\/\/[^\s<]+|(?:^|\s)@[A-Za-z0-9_]{4,32})/g);
  return parts.map((p, i) => {
    if (/^https?:\/\//.test(p)) return <a key={i} href={p}>{p}</a>;
    const m = /^(\s?)@([A-Za-z0-9_]{4,32})$/.exec(p);
    if (m) return <span key={i}>{m[1]}<a href={`https://t.me/${m[2]}`}>@{m[2]}</a></span>;
    return p;
  });
}
