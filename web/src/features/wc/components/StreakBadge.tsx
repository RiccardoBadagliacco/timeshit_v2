import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Icon } from "@/components/ui/Icon";
import { cn } from "@/lib/cn";

interface StreakBadgeProps {
  current: number;
  record: number;
}

// Ink and sun like the clock chip, so it reads as part of the sky hero and not as a tile of its own.
export function StreakBadge({ current, record }: StreakBadgeProps) {
  const running = current > 0;
  return (
    <p className="m-0 flex flex-1 items-center gap-2 rounded-chip bg-ink px-3 py-1 text-cream">
      <Icon name="flame" size={22} strokeWidth={2} className={cn("shrink-0 text-sun", running && "fill-sun")} />
      {running && <AnimatedNumber value={current} className="font-display text-title leading-none text-sun" />}
      <span className="flex flex-col gap-1">
        <span className="font-display text-label leading-none whitespace-nowrap">{running ? "di fila" : "Inizia la serie"}</span>
        {record > 0 && <span className="text-caption leading-none font-black whitespace-nowrap text-sun">record {record}</span>}
      </span>
    </p>
  );
}
