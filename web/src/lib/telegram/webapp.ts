import type { TelegramWebApp } from "./types";

export function getWebApp(): TelegramWebApp | null {
  if (typeof window === "undefined") return null;
  return window.Telegram?.WebApp ?? null;
}

// The script also defines WebApp in a plain browser, with an empty initData: that is "outside Telegram".
export function getInitDataRaw(): string | null {
  const initData = getWebApp()?.initData;
  return initData ? initData : null;
}

// Always the system browser, never Telegram's own view: the site opened there installs as a standalone app.
// Android is steered to Chrome, the browser that turns the site into an installable app.
export function openInBrowser(url: string): void {
  const webApp = getWebApp();
  if (webApp === null) throw new Error("Telegram WebApp unavailable");
  const chrome = webApp.platform === "android" && webApp.isVersionAtLeast("7.6");
  if (chrome) webApp.openLink(url, { try_browser: "chrome" });
  else webApp.openLink(url);
}
