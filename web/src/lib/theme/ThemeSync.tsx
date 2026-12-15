"use client";

import { useLayoutEffect } from "react";
import { useResolvedTheme } from "./useResolvedTheme";

// Writes the active theme on <html> (the inline script in the root layout already did it before first paint)
// and keeps the browser chrome colour in step with the page.
export function ThemeSync() {
  const theme = useResolvedTheme();

  useLayoutEffect(() => {
    const root = document.documentElement;
    root.dataset.theme = theme;
    const background = getComputedStyle(root).getPropertyValue("--color-bg").trim();
    if (background) document.querySelector('meta[name="theme-color"]')?.setAttribute("content", background);
  }, [theme]);

  return null;
}
