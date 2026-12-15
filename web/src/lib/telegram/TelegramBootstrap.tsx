"use client";

import { useEffect } from "react";
import { useResolvedTheme } from "@/lib/theme/useResolvedTheme";
import { getWebApp } from "./webapp";

function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// Tells Telegram the app is ready, uses the full height and matches the chrome to the page.
export function TelegramBootstrap() {
  const theme = useResolvedTheme();

  useEffect(() => {
    const webApp = getWebApp();
    if (!webApp?.initData) return;
    webApp.ready();
    webApp.expand();
  }, []);

  // ThemeSync has already written data-theme (layout effects run before this one), so the token is the active theme's.
  useEffect(() => {
    const webApp = getWebApp();
    if (!webApp?.initData || !webApp.isVersionAtLeast("6.1")) return;
    const bg = token("--color-bg");
    if (!bg) return;
    try {
      webApp.setHeaderColor(bg);
      webApp.setBackgroundColor(bg);
    } catch {
      // Older clients reject colours they do not know; the default chrome is fine.
    }
  }, [theme]);

  return null;
}
