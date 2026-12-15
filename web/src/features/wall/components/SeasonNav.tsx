import { Icon } from "@/components/ui/Icon";
import { neighbours } from "../lib/seasons";

interface SeasonNavProps {
  season: number;
  /** Seasons that have a wall, ascending. Empty while they are not known yet. */
  years: readonly number[];
  onSelect: (year: number) => void;
}

// 44px hit area around a 36px key.
const ARROW =
  "press flex size-11 cursor-pointer items-center justify-center rounded-key border-0 bg-transparent p-0 text-fg disabled:cursor-not-allowed disabled:opacity-40";
const KEY = "flex size-9 items-center justify-center rounded-key border-2 border-line bg-surface";

export function SeasonNav({ season, years, onSelect }: SeasonNavProps) {
  const { prev, next } = neighbours(years, season);
  return (
    <div role="group" aria-label="Stagione" className="flex flex-none items-center">
      <button type="button" aria-label="Stagione precedente" disabled={prev === null} onClick={() => prev !== null && onSelect(prev)} className={ARROW}>
        <span className={KEY}>
          <Icon name="chevron-left" size={18} strokeWidth={3} />
        </span>
      </button>
      <span aria-live="polite" className="min-w-[52px] text-center font-display text-title leading-none">
        {season}
      </span>
      <button type="button" aria-label="Stagione successiva" disabled={next === null} onClick={() => next !== null && onSelect(next)} className={ARROW}>
        <span className={KEY}>
          <Icon name="chevron-right" size={18} strokeWidth={3} />
        </span>
      </button>
    </div>
  );
}
