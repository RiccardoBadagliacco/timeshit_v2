import type { LeaderboardRowOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import type { OpenDuel } from "../hooks/useDuelSheet";
import { formatKg, playerName, rowLabel, rowMeta } from "../lib/format";
import { PlayerAvatar } from "./PlayerAvatar";

// Visual order 2-1-3 with the winner tallest; the DOM (and so screen readers) keeps 1-2-3.
const PLACES: Record<number, { order: string; height: string; rank: string; delay: string }> = {
  1: { order: "order-2", height: "min-h-[204px]", rank: "text-season-big", delay: "stagger-3" },
  2: { order: "order-1", height: "min-h-[168px]", rank: "text-stat", delay: "stagger-1" },
  3: { order: "order-3", height: "min-h-[152px]", rank: "text-title", delay: "stagger-2" },
};

interface PodiumSpotProps {
  row: LeaderboardRowOut;
  onDuel: OpenDuel;
}

export function PodiumSpot({ row, onDuel }: PodiumSpotProps) {
  const place = PLACES[row.rank] ?? PLACES[3]!;
  const first = row.rank === 1;
  const face = row.is_me
    ? "border-3 border-ink bg-cream text-ink shadow-entry"
    : first
      ? "border-3 border-ink bg-sun text-ink shadow-sun"
      : "border-2 border-line bg-surface text-cream";
  const body = (
    <>
      {first && (
        <svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true" className="shrink-0">
          <path d="M3 18l-1-11 6 5 4-8 4 8 6-5-1 11z" strokeWidth="2" strokeLinejoin="round" className="fill-cream stroke-ink" />
        </svg>
      )}
      <PlayerAvatar player={row.user} size="md" />
      <span aria-hidden="true" className={cn("font-display leading-none", place.rank)}>
        #{row.rank}
      </span>
      <span aria-hidden="true" className="text-body font-black break-all">
        {playerName(row.user)}
        {row.is_me && " (tu)"}
      </span>
      <span aria-hidden="true" className="text-body font-black">
        {formatKg(row.kg)} kg
      </span>
      <span aria-hidden="true" className={cn("text-small", first || row.is_me ? "text-ink" : "text-mute")}>
        {rowMeta(row)}
      </span>
    </>
  );
  const box = cn(
    "flex w-full flex-col items-center justify-center gap-1 rounded-tile px-1 py-2 text-center",
    place.height,
    face,
  );
  return (
    <li className={cn("animate-pop-in", place.order, place.delay)}>
      {row.is_me ? (
        <div className={box}>
          {body}
          <span className="sr-only">{rowLabel(row)}</span>
        </div>
      ) : (
        <button
          type="button"
          aria-label={rowLabel(row)}
          aria-haspopup="dialog"
          onClick={(event) => onDuel(row.user, event.currentTarget)}
          className={cn("press cursor-pointer", first ? "press-drop-6" : "", box)}
        >
          {body}
        </button>
      )}
    </li>
  );
}
