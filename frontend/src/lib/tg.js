export const tg = window.Telegram?.WebApp;
export const inTg = !!(tg && tg.initData);
export const INIT = tg?.initData || "";

export function setupTelegram() {
  if (inTg) document.body.classList.add("in-tg");
  if (tg) {
    tg.ready();
    tg.expand();
    try { tg.setHeaderColor("#0d0d0f"); tg.setBackgroundColor("#0b0b0d"); } catch (e) {}
    try { if (tg.isVersionAtLeast?.("7.7")) tg.disableVerticalSwipes(); } catch (e) {}
  }
  document.addEventListener("click", (e) => {
    if (!inTg || e.defaultPrevented) return;
    const a = e.target.closest("a[href]");
    if (!a) return;
    const href = a.getAttribute("href");
    if (/^https:\/\/t\.me\//.test(href)) { e.preventDefault(); tg.openTelegramLink(href); }
    else if (/^https?:\/\//.test(href)) { e.preventDefault(); tg.openLink(href); }
  });
}

export function haptic(kind) {
  try {
    if (kind === "select") tg?.HapticFeedback?.selectionChanged();
    else tg?.HapticFeedback?.notificationOccurred(kind);
  } catch (e) {}
}

export const tme = (h) => "https://t.me/" + h;
