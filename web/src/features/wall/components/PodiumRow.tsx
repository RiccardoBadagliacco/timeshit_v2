import { cn } from "@/lib/cn";
import { playerName } from "@/lib/format";
import { detailKind, medalOf } from "../lib/podium";
import type { WallAwardOut, WallPlaceOut } from "../types";
import { AwardDetail } from "./AwardDetail";

interface PodiumRowProps {
  award: Pick<WallAwardOut, "code" | "title">;
  place: WallPlaceOut;
}

export function PodiumRow({ award, place }: PodiumRowProps) {
  const first = place.rank === 1;
  const medal = medalOf(place.rank);
  const kind = detailKind(award);
  const tied = place.entries.length > 1;
  const names = place.entries.map((entry) => playerName(entry.user)).join(" / ");
  // Everyone tied on a rank has the same value, so it is shown once.
  const display = place.entries[0]?.display ?? "";
  return (
    <li
      className={cn(
        "flex items-start gap-2.5 rounded-key px-3 py-2",
        first ? "border-3 border-ink bg-sun text-ink" : "border-2 border-line bg-bg",
      )}
    >
      <span aria-hidden="true" className="flex-none text-title leading-none">
        {medal.emoji}
      </span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <p className="m-0 flex items-baseline justify-between gap-2.5">
          <span className="sr-only">{medal.label}: </span>
          <span className="min-w-0 text-lead font-black break-words">{names}</span>
          <span className="flex-none font-display text-lead leading-none">{display}</span>
        </p>
        {kind &&
          place.entries.map((entry) => (
            <AwardDetail
              key={entry.user.handle}
              kind={kind}
              items={entry.detail}
              label={tied ? `${award.title}: ${playerName(entry.user)}` : award.title}
              first={first}
            />
          ))}
      </div>
    </li>
  );
}
