import { cn } from "@/lib/cn";

export type ButtonVariant = "primary" | "outline" | "light" | "inset";
export type ButtonSize = "md" | "icon";

const BASE =
  "inline-flex cursor-pointer items-center justify-center gap-2 no-underline disabled:cursor-not-allowed disabled:opacity-60";

const VARIANTS: Record<ButtonVariant, string> = {
  primary:
    "border-3 border-ink bg-sun text-ink shadow-press rounded-tile font-display active:translate-y-[3px] active:shadow-none",
  outline: "border-2 border-line bg-surface font-black text-cream rounded-chip",
  light: "border-2 border-ink bg-cream font-black text-ink rounded-pill",
  inset: "border-2 border-line bg-bg font-black text-cream rounded-key",
};

const SIZES: Record<ButtonSize, string> = {
  md: "min-h-11 px-4 text-body",
  icon: "size-11 p-0",
};

export function buttonStyles(variant: ButtonVariant, size: ButtonSize, className?: string): string {
  return cn(BASE, VARIANTS[variant], SIZES[size], className);
}
