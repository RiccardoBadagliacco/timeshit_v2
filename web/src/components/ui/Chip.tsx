import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

export type ChipTone = "ink" | "sun" | "sky" | "cream";
export type ChipTilt = "none" | "left" | "right";
export type ChipSize = "sm" | "md";

const TONES: Record<ChipTone, string> = {
  ink: "bg-ink text-sun border-transparent",
  sun: "bg-sun text-ink border-ink",
  sky: "bg-sky text-ink border-ink",
  cream: "bg-cream text-ink border-ink",
};

const TILTS: Record<ChipTilt, string> = {
  none: "",
  left: "-rotate-2",
  right: "rotate-4",
};

const SIZES: Record<ChipSize, string> = {
  sm: "border-2 px-2.5 py-1.5 text-label tracking-badge",
  md: "border-3 px-2.5 py-2 text-body",
};

interface ChipProps {
  tone?: ChipTone;
  tilt?: ChipTilt;
  size?: ChipSize;
  children: ReactNode;
}

export function Chip({ tone = "ink", tilt = "none", size = "sm", children }: ChipProps) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-chip font-display leading-none",
        SIZES[size],
        TONES[tone],
        TILTS[tilt],
      )}
    >
      {children}
    </span>
  );
}
