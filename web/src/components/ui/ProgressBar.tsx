import { cn } from "@/lib/cn";

export type ProgressTone = "sun" | "sky" | "edge" | "brown" | "cream";
export type ProgressSize = "lg" | "md" | "sm";

const TONES: Record<ProgressTone, string> = {
  sun: "fill-sun",
  sky: "fill-sky",
  edge: "fill-cream-edge",
  brown: "fill-brown",
  cream: "fill-cream",
};

const SIZES: Record<ProgressSize, { track: string; radius: number }> = {
  lg: { track: "h-3", radius: 6 },
  md: { track: "h-2", radius: 4 },
  sm: { track: "h-1.5", radius: 3 },
};

interface ProgressBarProps {
  value: number;
  max: number;
  /** Without a label the bar is decorative and hidden from assistive tech. */
  label?: string;
  tone?: ProgressTone;
  size?: ProgressSize;
  className?: string;
}

// The fill is an SVG attribute (not an inline style) so it also works under a strict style-src CSP.
// The key replays the slide-in whenever the value changes, so a gained XP never snaps.
export function ProgressBar({ value, max, label, tone = "sun", size = "md", className }: ProgressBarProps) {
  const ratio = max > 0 ? Math.min(Math.max(value / max, 0), 1) : 0;
  const { track, radius } = SIZES[size];
  return (
    <div
      role={label ? "progressbar" : undefined}
      aria-label={label}
      aria-valuemin={label ? 0 : undefined}
      aria-valuemax={label ? max : undefined}
      aria-valuenow={label ? Math.min(Math.max(value, 0), max) : undefined}
      aria-hidden={label ? undefined : true}
      className={cn("overflow-hidden rounded-pill bg-ink", track, className)}
    >
      <svg width="100%" height="100%" aria-hidden="true" className="block">
        <rect
          key={ratio}
          width={`${ratio * 100}%`}
          height="100%"
          rx={radius}
          className={cn("animate-bar-fill [transform-box:fill-box]", TONES[tone])}
        />
      </svg>
    </div>
  );
}
