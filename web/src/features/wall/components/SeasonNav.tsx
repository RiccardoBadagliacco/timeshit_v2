import { Icon } from "@/components/ui/Icon";
import { neighbours } from "../lib/seasons";

interface SeasonNavProps {
  season: number;
  /** Seasons that have a wall, ascending. Empty while they are not known yet. */
  years: readonly number[];
  onSelect: (year: number) => void;
}

const ARROW =
  "press flex size-9 cursor-pointer items-center justify-center rounded-key border-2 border-line bg-surface p-0 text-cream disabled:cursor-not-allowed disabled:opacity-40";

export function SeasonNav({ season, years, onSelect }: SeasonNavProps) {
  const { prev, next } = neighbours(years, season);
  return (
    <div role="group" aria-label="Stagione" className="flex flex-none items-center gap-1.5">
      <button type="button" aria-label="Stagione precedente" disabled={prev === null} onClick={() => prev !== null && onSelect(prev)} className={ARROW}>
        <Icon name="chevron-left" size={18} strokeWidth={3} />
      </button>
      <span aria-live="polite" className="min-w-[52px] text-center font-display text-season leading-none">
        {season}
      </span>
      <button type="button" aria-label="Stagione successiva" disabled={next === null} onClick={() => next !== null && onSelect(next)} className={ARROW}>
        <Icon name="chevron-right" size={18} strokeWidth={3} />
      </button>
    </div>
  );
}
