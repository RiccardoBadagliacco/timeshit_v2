"use client";

import { useEffect, useState } from "react";
import type { TelegramHomeScreenStatus } from "./types";
import { canAddToHomeScreen, getWebApp } from "./webapp";

export interface TelegramHomeScreen {
  /** `null` until Telegram answers, and for good on clients that cannot add a shortcut (before Bot API 8.0, or "unsupported"). */
  status: Exclude<TelegramHomeScreenStatus, "unsupported"> | null;
  /** Asks Telegram to show its "add to Home Screen" prompt; the result arrives as a status change. */
  add: () => void;
}

const STATUSES: readonly string[] = ["unknown", "added", "missed", "unsupported"];

function parseStatus(value: unknown): TelegramHomeScreenStatus | null {
  return typeof value === "string" && STATUSES.includes(value) ? (value as TelegramHomeScreenStatus) : null;
}

export function useTelegramHomeScreen(): TelegramHomeScreen {
  const [status, setStatus] = useState<TelegramHomeScreenStatus | null>(null);

  useEffect(() => {
    const webApp = getWebApp();
    if (!canAddToHomeScreen(webApp)) return;
    const onChecked = (params?: { status?: TelegramHomeScreenStatus }) => {
      const next = parseStatus(params?.status);
      if (next) setStatus(next);
    };
    const onAdded = () => setStatus("added");
    webApp.onEvent("homeScreenChecked", onChecked);
    webApp.onEvent("homeScreenAdded", onAdded);
    webApp.checkHomeScreenStatus?.((result) => onChecked({ status: result }));
    return () => {
      webApp.offEvent("homeScreenChecked", onChecked);
      webApp.offEvent("homeScreenAdded", onAdded);
    };
  }, []);

  return {
    status: status === "unsupported" ? null : status,
    add: () => getWebApp()?.addToHomeScreen?.(),
  };
}
