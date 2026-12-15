import { cn } from "@/lib/cn";

export type SkeletonShape = "line" | "block" | "circle";
export type SkeletonRadius = "chip" | "key" | "cell" | "tile" | "trigger" | "entry" | "hud" | "card";
export type SkeletonTone = "surface" | "line" | "cream";

const RADII: Record<SkeletonRadius, string> = {
  chip: "rounded-chip",
  key: "rounded-key",
  cell: "rounded-cell",
  tile: "rounded-tile",
  trigger: "rounded-trigger",
  entry: "rounded-entry",
  hud: "rounded-hud",
  card: "rounded-card",
};

// "surface" is a tile on the page background (same face as the real tiles), "line" a shape drawn inside a surface tile,
// "cream" a shape drawn inside a cream box.
const TONES: Record<SkeletonTone, string> = {
  surface: "border-2 border-line bg-surface motion-safe:after:via-line/60",
  line: "bg-line motion-safe:after:via-mute/20",
  cream: "bg-cream-line motion-safe:after:via-cream/60",
};

interface SkeletonProps {
  /** `line` and `circle` are always pill-shaped; `block` takes `radius`. */
  shape?: SkeletonShape;
  radius?: SkeletonRadius;
  /** Defaults to `surface` for blocks and `line` for lines and circles. */
  tone?: SkeletonTone;
  /** Size and layout only (`h-4 w-2/3`, `size-12 shrink-0`): fixed Tailwind classes, never an inline style (CSP). */
  className?: string;
}

// The sweep is a transform-only gradient on ::after and exists only under motion-safe: with reduced motion the shape stays static.
export function Skeleton({ shape = "block", radius = "tile", tone, className }: SkeletonProps) {
  const face = tone ?? (shape === "block" ? "surface" : "line");
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative block overflow-hidden",
        "motion-safe:after:absolute motion-safe:after:inset-0 motion-safe:after:animate-shimmer motion-safe:after:bg-linear-to-r motion-safe:after:from-transparent motion-safe:after:to-transparent",
        shape === "block" ? RADII[radius] : "rounded-pill",
        TONES[face],
        className,
      )}
    />
  );
}
