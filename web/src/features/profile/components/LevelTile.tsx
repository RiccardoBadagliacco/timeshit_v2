import { AnimatedNumber } from "@/components/ui/AnimatedNumber";

interface LevelTileProps {
  level: number;
}

export function LevelTile({ level }: LevelTileProps) {
  return (
    <div
      role="img"
      aria-label={`Livello ${level}`}
      className="flex size-[54px] shrink-0 -rotate-5 animate-pop-in flex-col items-center justify-center gap-1 rounded-tile border-3 border-ink bg-sky text-ink"
    >
      <span aria-hidden="true" className="text-caption leading-none font-black tracking-[0.12em]">
        LVL
      </span>
      <AnimatedNumber value={level} from={1} className="font-display text-title leading-none" />
    </div>
  );
}
