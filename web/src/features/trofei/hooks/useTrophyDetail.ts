"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type OpenTrophy = (code: string, trigger: HTMLElement | null) => void;

// Focus goes back to the tapped card explicitly: not every browser restores it after a native dialog closes
// (Safari does not focus a button on click, so the dialog would have nothing to return to).
export function useTrophyDetail() {
  const [code, setCode] = useState<string | null>(null);
  const trigger = useRef<HTMLElement | null>(null);

  const open = useCallback<OpenTrophy>((next, element) => {
    trigger.current = element;
    setCode(next);
  }, []);

  const close = useCallback(() => setCode(null), []);

  useEffect(() => {
    if (code === null) trigger.current?.focus();
  }, [code]);

  return { code, open, close };
}
