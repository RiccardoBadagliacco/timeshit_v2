"use client";

import { useEffect } from "react";

/** Keeps the screen on while `active`; the lock is lost whenever the tab is hidden, so it is asked again on return. */
export function useWakeLock(active: boolean): void {
  useEffect(() => {
    if (!active || typeof navigator === "undefined" || !("wakeLock" in navigator)) return;
    let sentinel: WakeLockSentinel | null = null;
    let cancelled = false;

    async function acquire(): Promise<void> {
      try {
        const lock = await navigator.wakeLock.request("screen");
        if (cancelled) void lock.release();
        else sentinel = lock;
      } catch {
        // Refused (battery saver, unsupported webview): the show still works, the screen may just dim.
      }
    }

    function onVisible(): void {
      if (document.visibilityState === "visible" && (sentinel === null || sentinel.released)) void acquire();
    }

    void acquire();
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisible);
      void sentinel?.release().catch(() => undefined);
    };
  }, [active]);
}
