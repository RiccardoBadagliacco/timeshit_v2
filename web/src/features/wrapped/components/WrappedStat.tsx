import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type WrappedStatTone = "cream" | "sky";

const TONES: Record<WrappedStatTone, string> = {
  cream: "bg-cream",
  sky: "bg-sky",
};

interface WrappedStatProps {
  /** Read by screen readers before the value; the tile itself shows only value and caption. */
  label: string;
  value: ReactNode;
  caption: string;
  tone?: WrappedStatTone;
  className?: string;
}

// Lives inside a <dl>: the term (hidden label) and its two descriptions are announced together.
export function WrappedStat({ label, value, caption, tone = "cream", className }: WrappedStatProps) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1 rounded-tile border-2 border-ink p-3 text-ink", TONES[tone], className)}>
      <dt className="sr-only">{label}</dt>
      <dd className="m-0 font-display text-title leading-none break-words">{value}</dd>
      <dd className="m-0 text-caption leading-tight font-black">{caption}</dd>
    </div>
  );
}
