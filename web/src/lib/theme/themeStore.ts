import { readStorage, writeStorage } from "@/lib/storage/safeStorage";
import { getWebApp } from "@/lib/telegram/webapp";
import { THEME_STORAGE_KEY, parseThemePreference, resolveTheme, type ResolvedTheme, type ThemePreference } from "./theme";

const LIGHT_QUERY = "(prefers-color-scheme: light)";

let preference: ThemePreference | null = null;
const listeners = new Set<() => void>();

export function getThemePreference(): ThemePreference {
  preference ??= parseThemePreference(readStorage(THEME_STORAGE_KEY));
  return preference;
}

export function setThemePreference(next: ThemePreference): void {
  preference = next;
  writeStorage(THEME_STORAGE_KEY, next);
  listeners.forEach((listener) => listener());
}

// Inside Telegram the client decides (WebApp also exists in a plain browser, but with an empty initData and a meaningless colorScheme).
export function getSystemScheme(): ResolvedTheme {
  const webApp = getWebApp();
  if (webApp?.initData) return webApp.colorScheme === "light" ? "light" : "dark";
  return window.matchMedia(LIGHT_QUERY).matches ? "light" : "dark";
}

export function getResolvedTheme(): ResolvedTheme {
  return resolveTheme(getThemePreference(), getSystemScheme());
}

export function subscribeTheme(onChange: () => void): () => void {
  const webApp = getWebApp();
  const query = window.matchMedia(LIGHT_QUERY);
  listeners.add(onChange);
  query.addEventListener("change", onChange);
  webApp?.onEvent("themeChanged", onChange);
  return () => {
    listeners.delete(onChange);
    query.removeEventListener("change", onChange);
    webApp?.offEvent("themeChanged", onChange);
  };
}
