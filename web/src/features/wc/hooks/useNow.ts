"use client";

import { useEffect, useState } from "react";

/** Date.now() refreshed every `stepMs`, for clocks that must not freeze on a screen left open. */
export function useNow(stepMs: number): number {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), stepMs);
    return () => window.clearInterval(id);
  }, [stepMs]);

  return now;
}
