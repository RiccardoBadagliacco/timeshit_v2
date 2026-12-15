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

// Home Screen shortcuts need Bot API 8.0: older clients lack the methods, and a newer one may still answer "unsupported".
export function canAddToHomeScreen(webApp: TelegramWebApp | null): webApp is TelegramWebApp {
  return (
    webApp !== null &&
    webApp.initData !== "" &&
    webApp.isVersionAtLeast("8.0") &&
    typeof webApp.addToHomeScreen === "function" &&
    typeof webApp.checkHomeScreenStatus === "function"
  );
}
