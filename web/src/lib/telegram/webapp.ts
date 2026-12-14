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
