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
    <div className={cn("flex min-w-0 flex-col gap-[3px] rounded-tile border-2 border-line bg-surface px-2.5 pt-2.5 pb-2", className)}>
      <span className="text-tiny font-black tracking-label text-mute">{label}</span>
      <span className="font-display text-stat leading-none">{value}</span>
      <span className="text-label font-bold text-mute">{caption}</span>
    </div>
  );
}
