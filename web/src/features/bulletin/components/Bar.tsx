import { cn } from "@/lib/cn";
import type { BarTone } from "../lib/breakdown";

const TONES: Record<BarTone, string> = {
  sun: "fill-sun",
  sky: "fill-sky",
  line: "fill-line",
};

interface BarProps {
  /** Share of the track, 0-100. */
  width: number;
  tone: BarTone;
}

// Decorative: the row it sits in says the same in text. The width is an SVG attribute, which the style-src 'self' CSP allows.
export function Bar({ width, tone }: BarProps) {
  return (
    <div aria-hidden="true" className="h-2 overflow-hidden rounded-pill bg-ink">
      <svg width="100%" height="100%" className="block">
        <rect
          width={`${Math.min(Math.max(width, 0), 100)}%`}
          height="100%"
          rx="4"
          className={cn("animate-bar-fill [transform-box:fill-box]", TONES[tone])}
        />
      </svg>
    </div>
  );
}
