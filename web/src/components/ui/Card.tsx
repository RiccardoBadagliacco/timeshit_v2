import type { HTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export type CardTone = "surface" | "sky" | "cream";
export type CardRadius = "card" | "hud";

const TONES: Record<CardTone, string> = {
  surface: "border-2 border-line bg-surface text-cream shadow-card",
  sky: "border-3 border-ink bg-sky text-ink shadow-sky",
  cream: "border-3 border-ink bg-cream text-ink shadow-sheet",
};

const RADII: Record<CardRadius, string> = {
  card: "rounded-card",
  hud: "rounded-hud",
};

interface CardProps extends Omit<HTMLAttributes<HTMLDivElement>, "className"> {
  tone?: CardTone;
  radius?: CardRadius;
  /** Layout and spacing only: colours, border, radius and shadow come from tone and radius. */
  className?: string;
}

export function Card({ tone = "surface", radius = "card", className, ...rest }: CardProps) {
  return (
    <div
      data-surface={tone === "cream" ? "cream" : undefined}
      className={cn(RADII[radius], TONES[tone], className)}
      {...rest}
    />
  );
}
