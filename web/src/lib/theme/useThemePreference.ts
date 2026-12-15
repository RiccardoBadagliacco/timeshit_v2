"use client";

import { useSyncExternalStore } from "react";
import type { ThemePreference } from "./theme";
import { getThemePreference, setThemePreference, subscribeTheme } from "./themeStore";

function getServerPreference(): ThemePreference {
  return "auto";
}

export function useThemePreference(): readonly [ThemePreference, (next: ThemePreference) => void] {
  const preference = useSyncExternalStore(subscribeTheme, getThemePreference, getServerPreference);
  return [preference, setThemePreference];
}
