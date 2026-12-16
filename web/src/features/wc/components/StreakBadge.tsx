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
  const recordLine = record > 0 ? `record ${record}` : null;
  return (
    <p className="relative z-10 m-0 flex min-h-14 -rotate-1 items-center gap-3 rounded-tile bg-ink px-3 py-2 text-cream">
      <Icon name="flame" size={40} strokeWidth={2} className={cn("text-sun", running && "fill-sun")} />
      {running ? (
        <>
          <AnimatedNumber value={current} className="font-display text-stat leading-none text-sun" />
          <span className="font-display text-label leading-tight">{current === 1 ? "giorno di fila" : "giorni di fila"}</span>
          {recordLine && <span className="ml-auto shrink-0 text-caption leading-none font-black whitespace-nowrap">{recordLine}</span>}
        </>
      ) : (
        <span className="flex flex-col gap-1">
          <span className="font-display text-body leading-tight">Inizia la serie oggi</span>
          {recordLine && <span className="text-caption leading-none font-black">{recordLine}</span>}
        </span>
      )}
    </p>
  );
}
