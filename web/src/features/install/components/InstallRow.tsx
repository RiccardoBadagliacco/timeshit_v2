"use client";

import { useTelegram } from "@/lib/telegram";
import { BrowserInstallRow } from "./BrowserInstallRow";
import { TelegramInstallRow } from "./TelegramInstallRow";

// Whatever the entry point, the installed app is the site in the browser, never Telegram: inside
// Telegram the row hands over to the system browser, where the PWA install happens.
export function InstallRow() {
  const telegram = useTelegram();
  return telegram === null ? <BrowserInstallRow /> : <TelegramInstallRow />;
}
