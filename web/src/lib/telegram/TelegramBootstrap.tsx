"use client";

import { useEffect } from "react";
import { getWebApp } from "./webapp";

function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// Tells Telegram the app is ready, uses the full height and matches the chrome to the page.
export function TelegramBootstrap() {
  useEffect(() => {
    const webApp = getWebApp();
    if (!webApp?.initData) return;
    webApp.ready();
    webApp.expand();
    if (!webApp.isVersionAtLeast("6.1")) return;
    const bg = token("--color-bg");
    if (!bg) return;
    try {
      webApp.setHeaderColor(bg);
      webApp.setBackgroundColor(bg);
    } catch {
      // Older clients reject colours they do not know; the default chrome is fine.
    }
  }, []);

  return null;
}
