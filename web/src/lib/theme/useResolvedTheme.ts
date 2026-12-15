"use client";

import { useSyncExternalStore } from "react";
import type { ResolvedTheme } from "./theme";
import { getResolvedTheme, subscribeTheme } from "./themeStore";

// Only effects read this (nothing is rendered from it), so the "server" snapshot may be the real client value:
// the first hydration pass must not apply the wrong theme over the one the inline script already set.
function getInitialTheme(): ResolvedTheme {
  return typeof window === "undefined" ? "dark" : getResolvedTheme();
}

export function useResolvedTheme(): ResolvedTheme {
  return useSyncExternalStore(subscribeTheme, getResolvedTheme, getInitialTheme);
}
