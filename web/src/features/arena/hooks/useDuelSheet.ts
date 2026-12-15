"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { PlayerOut } from "@/lib/api/types";

export type OpenDuel = (opponent: PlayerOut, trigger: HTMLElement) => void;

// Focus goes back to the tapped row explicitly: Safari does not focus a button on click, so the dialog would have nothing to return to.
export function useDuelSheet() {
  const [opponent, setOpponent] = useState<PlayerOut | null>(null);
  const trigger = useRef<HTMLElement | null>(null);

  const open = useCallback<OpenDuel>((next, element) => {
    trigger.current = element;
    setOpponent(next);
  }, []);

  const close = useCallback(() => setOpponent(null), []);

  useEffect(() => {
    if (opponent === null) trigger.current?.focus();
  }, [opponent]);

  return { opponent, open, close };
}
