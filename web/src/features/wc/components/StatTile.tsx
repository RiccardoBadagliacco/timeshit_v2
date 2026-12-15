import type { ReactNode } from "react";
import { cn } from "@/lib/cn";

interface StatTileProps {
  label: string;
  value: ReactNode;
  caption: ReactNode;
  className?: string;
}

export function StatTile({ label, value, caption, className }: StatTileProps) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1 rounded-tile border-2 border-line bg-surface px-3 pt-3 pb-2", className)}>
      <span className="text-caption font-black tracking-label text-mute">{label}</span>
      <span className="font-display text-heading leading-none">{value}</span>
      <span className="text-label font-bold text-mute">{caption}</span>
    </div>
  );
}
