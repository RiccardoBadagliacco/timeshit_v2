import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";

interface KpiTileProps {
  value: number;
  label: string;
  /** Position among its siblings, for the staggered entrance. */
  index: number;
}

export function KpiTile({ value, label, index }: KpiTileProps) {
  return (
    <div
      className={cn(
        "flex min-w-0 animate-pop-in flex-col items-center gap-[3px] rounded-tile border-2 border-line bg-surface px-1 py-2.5 text-center",
        stagger(index),
      )}
    >
      <AnimatedNumber value={value} className="font-display text-stat leading-none text-accent" />
      <span className="text-label leading-tight font-black tracking-kpi text-mute">{label}</span>
    </div>
  );
}
