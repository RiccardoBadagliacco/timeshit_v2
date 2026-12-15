import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { cn } from "@/lib/cn";
import { playerName } from "@/lib/format";
import { detailKind, type DetailKind } from "../lib/podium";
import type { WallAwardOut, WallEntryOut, WallPlaceOut } from "../types";
import { AwardDetail } from "./AwardDetail";
import { Medal } from "./Medal";

interface PodiumRowProps {
  award: Pick<WallAwardOut, "code" | "title">;
  place: WallPlaceOut;
}

interface PlayerLineProps {
  entry: WallEntryOut;
  award: Pick<WallAwardOut, "title">;
  kind: DetailKind | null;
  first: boolean;
  tied: boolean;
}

function PlayerLine({ entry, award, kind, first, tied }: PlayerLineProps) {
  const name = playerName(entry.user);
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="flex min-w-0 items-center gap-2">
        <PlayerAvatar player={entry.user} />
        <span className="min-w-0 text-lead font-black break-words">{name}</span>
      </span>
      {kind && (
        <AwardDetail kind={kind} items={entry.detail} label={tied ? `${award.title}: ${name}` : award.title} first={first} />
      )}
    </div>
  );
}

export function PodiumRow({ award, place }: PodiumRowProps) {
  const first = place.rank === 1;
  const kind = detailKind(award);
  const tied = place.entries.length > 1;
  // Everyone tied on a rank has the same value, so it is shown once.
  const display = place.entries[0]?.display ?? "";
  const names = place.entries.map((entry) => playerName(entry.user)).join(", ");
  return (
    <li
      className={cn(
        "flex items-start gap-2.5 rounded-key px-3 py-2",
        first ? "border-3 border-ink bg-sun text-ink" : "border-2 border-line bg-bg",
      )}
    >
      <Medal rank={place.rank} />
      <div className="flex min-w-0 flex-1 flex-col gap-2">
        {tied ? (
          <>
            <p className="m-0 flex items-center justify-between gap-2.5">
              <span
                className={cn(
                  "rounded-pill border-2 px-2 py-0.5 text-micro leading-none font-black tracking-label",
                  first ? "border-ink text-ink" : "border-line text-mute",
                )}
              >
                PARI MERITO · {place.entries.length}
              </span>
              <span className="flex-none font-display text-lead leading-none">{display}</span>
            </p>
            <ul aria-label={`Pari merito: ${names}`} className="m-0 flex list-none flex-col gap-2 p-0">
              {place.entries.map((entry) => (
                <li key={entry.user.handle}>
                  <PlayerLine entry={entry} award={award} kind={kind} first={first} tied />
                </li>
              ))}
            </ul>
          </>
        ) : (
          place.entries[0] && (
            <div className="flex items-start justify-between gap-2.5">
              <PlayerLine entry={place.entries[0]} award={award} kind={kind} first={first} tied={false} />
              <span className="flex-none pt-1.5 font-display text-lead leading-none">{display}</span>
            </div>
          )
        )}
      </div>
    </li>
  );
}
