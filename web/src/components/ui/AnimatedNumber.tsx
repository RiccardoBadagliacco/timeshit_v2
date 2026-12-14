"use client";

import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "@/lib/useReducedMotion";

interface AnimatedNumberProps {
  value: number;
  /** Where the first count-up starts; later changes count from what is on screen. */
  from?: number;
  durationMs?: number;
  format?: (value: number) => string;
  className?: string;
}

function easeOutCubic(progress: number): number {
  return 1 - (1 - progress) ** 3;
}

// While counting, screen readers get the final value and the moving digits are hidden from them;
// once it settles (or under reduced motion) the DOM is just the final value as plain text.
export function AnimatedNumber({ value, from = 0, durationMs = 700, format = String, className }: AnimatedNumberProps) {
  const reducedMotion = useReducedMotion();
  const [shown, setShown] = useState(from);
  const shownRef = useRef(from);

  useEffect(() => {
    if (reducedMotion) {
      shownRef.current = value;
      setShown(value);
      return;
    }
    const origin = shownRef.current;
    if (origin === value) return;
    const startedAt = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const progress = Math.min((now - startedAt) / durationMs, 1);
      const next = progress === 1 ? value : Math.round(origin + (value - origin) * easeOutCubic(progress));
      shownRef.current = next;
      setShown(next);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, reducedMotion, durationMs]);

  const display = reducedMotion ? value : shown;
  if (display === value) return <span className={className}>{format(value)}</span>;
  return (
    <span className={className}>
      <span className="sr-only">{format(value)}</span>
      <span aria-hidden="true">{format(display)}</span>
    </span>
  );
}
