import { ProgressBar, type ProgressTone } from "@/components/ui/ProgressBar";
import { stagger } from "@/components/ui/stagger";
import type { SeasonOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { describeSeason } from "../lib/seasonInfo";
import type { SeasonKind } from "../types";

const TAGS: Record<SeasonKind, { label: string; style: string }> = {
  current: { label: "IN CORSO", style: "bg-ink text-sun" },
  upcoming: { label: "IN ARRIVO", style: "bg-sky text-ink" },
  archive: { label: "ARCHIVIATA", style: "bg-ink-mute text-cream" },
};

const BAR_TONES: Record<SeasonKind, ProgressTone> = { current: "sky", upcoming: "sun", archive: "edge" };

interface SeasonOptionProps {
  season: SeasonOut;
  kind: SeasonKind;
  selected: boolean;
  now: number;
  /** Position in the list, for the staggered entrance. */
  index: number;
  autoFocus?: boolean;
  onSelect: (year: number) => void;
}

export function SeasonOption({ season, kind, selected, now, index, autoFocus, onSelect }: SeasonOptionProps) {
  const { description, elapsed } = describeSeason(season, kind, now);
  const tag = TAGS[kind];
  return (
    <button
      type="button"
      aria-pressed={selected}
      autoFocus={autoFocus}
      onClick={() => onSelect(season.year)}
      className={cn(
        "press flex min-h-16 w-full animate-slide-up cursor-pointer items-center gap-3 rounded-tile px-3 py-2.5 text-left text-ink",
        stagger(index + 1),
        selected ? "border-3 border-ink bg-sun" : "border-2 border-cream-line bg-transparent",
      )}
    >
      <span className="shrink-0 font-display text-season-big leading-none">{season.year}</span>
      <span className="flex min-w-0 flex-1 flex-col gap-[5px]">
        <span className={cn("self-start rounded-[6px] px-[7px] py-[3px] text-tiny leading-none font-black tracking-[0.08em]", tag.style)}>
          {tag.label}
        </span>
        <span className="text-small leading-tight font-bold text-ink-mute">{description}</span>
        <ProgressBar value={elapsed} max={1} size="sm" tone={BAR_TONES[kind]} />
      </span>
    </button>
  );
}
