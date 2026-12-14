"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import { useReducedMotion } from "@/lib/useReducedMotion";

// 24 pieces, 15 degrees apart. Literal classes: Tailwind only generates what it can read in the source.
const ANGLES = [
  "rotate-0",
  "rotate-15",
  "rotate-30",
  "rotate-45",
  "rotate-60",
  "rotate-75",
  "rotate-90",
  "rotate-105",
  "rotate-120",
  "rotate-135",
  "rotate-150",
  "rotate-165",
  "rotate-180",
  "rotate-195",
  "rotate-210",
  "rotate-225",
  "rotate-240",
  "rotate-255",
  "rotate-270",
  "rotate-285",
  "rotate-300",
  "rotate-315",
  "rotate-330",
  "rotate-345",
] as const;
const COLORS = ["bg-sun", "bg-sky", "bg-brown", "bg-cream"] as const;
const REACH = ["[--r:64px]", "[--r:96px]", "[--r:80px]"] as const;

const SAFETY_MS = 1500;

interface ConfettiProps {
  /** Called once the burst is over and its pieces are gone from the DOM. */
  onDone?: () => void;
}

// Bursts from the centre of the nearest positioned ancestor. Mount it to fire it, unmount it (or wait for onDone) to reset.
export function Confetti({ onDone }: ConfettiProps) {
  const reducedMotion = useReducedMotion();
  const [finished, setFinished] = useState(false);
  const ended = useRef(0);
  const finishedRef = useRef(false);
  const onDoneRef = useRef(onDone);

  useEffect(() => {
    onDoneRef.current = onDone;
  }, [onDone]);

  const finish = useCallback(() => {
    if (finishedRef.current) return;
    finishedRef.current = true;
    setFinished(true);
    onDoneRef.current?.();
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(finish, reducedMotion ? 0 : SAFETY_MS);
    return () => window.clearTimeout(timer);
  }, [finish, reducedMotion]);

  function countEnd() {
    ended.current += 1;
    if (ended.current >= ANGLES.length) finish();
  }

  if (finished || reducedMotion) return null;
  return (
    <span aria-hidden="true" className="pointer-events-none absolute top-1/2 left-1/2 size-0">
      {ANGLES.map((angle, index) => (
        <span key={angle} className={cn("absolute top-0 left-0", angle)}>
          <span
            onAnimationEnd={countEnd}
            className={cn(
              "-mt-1.25 -ml-0.75 block h-2.5 w-1.5 rounded-xs animate-confetti",
              COLORS[index % COLORS.length],
              REACH[index % REACH.length],
            )}
          />
        </span>
      ))}
    </span>
  );
}
