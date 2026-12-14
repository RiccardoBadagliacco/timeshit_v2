"use client";

import { useSyncExternalStore } from "react";
import type {
  TelegramBackButton,
  TelegramColorScheme,
  TelegramHapticFeedback,
  TelegramThemeParams,
  TelegramWebApp,
} from "./types";
import { getWebApp } from "./webapp";

export interface TelegramContext {
  readonly initDataRaw: string;
  readonly theme: { readonly colorScheme: TelegramColorScheme; readonly params: TelegramThemeParams };
  readonly BackButton: TelegramBackButton;
  readonly HapticFeedback: TelegramHapticFeedback;
  ready(): void;
  expand(): void;
}

function build(webApp: TelegramWebApp): TelegramContext {
  return {
    initDataRaw: webApp.initData,
    theme: { colorScheme: webApp.colorScheme, params: { ...webApp.themeParams } },
    BackButton: webApp.BackButton,
    HapticFeedback: webApp.HapticFeedback,
    ready: () => webApp.ready(),
    expand: () => webApp.expand(),
  };
}

let cached: TelegramContext | null = null;

function getSnapshot(): TelegramContext | null {
  const webApp = getWebApp();
  if (!webApp || !webApp.initData) return null;
  cached ??= build(webApp);
  return cached;
}

function getServerSnapshot(): null {
  return null;
}

function subscribe(onChange: () => void): () => void {
  const webApp = getWebApp();
  if (!webApp) return () => undefined;
  const onTheme = () => {
    cached = build(webApp);
    onChange();
  };
  webApp.onEvent("themeChanged", onTheme);
  return () => webApp.offEvent("themeChanged", onTheme);
}

export function useTelegram(): TelegramContext | null {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
