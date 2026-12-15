import { stagger } from "@/components/ui/stagger";
import type { LeaderboardRowOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { formatKg, playerName } from "@/lib/format";
import type { OpenDuel } from "../hooks/useDuelSheet";
import { rowLabel, rowMeta } from "../lib/format";
import { PlayerAvatar } from "./PlayerAvatar";

interface LeaderboardRowProps {
  row: LeaderboardRowOut;
  index: number;
  onDuel: OpenDuel;
}

export function LeaderboardRow({ row, index, onDuel }: LeaderboardRowProps) {
  const box = cn(
    "flex min-h-[52px] w-full items-center gap-2.5 rounded-key px-3 py-1.5 text-left",
    row.is_me ? "border-3 border-ink bg-cream text-ink shadow-entry" : "border-2 border-line bg-surface text-cream",
  );
  const body = (
    <>
      <span aria-hidden="true" className="w-[34px] flex-none font-display text-lead">
        #{row.rank}
      </span>
      <PlayerAvatar player={row.user} />
      <span aria-hidden="true" className="flex min-w-0 flex-1 flex-col gap-px">
        <span className="text-lead font-black break-all">
          {playerName(row.user)}
          {row.is_me && " (tu)"}
        </span>
        <span className={cn("text-small", row.is_me ? "text-ink" : "text-mute")}>{rowMeta(row)}</span>
      </span>
      <span aria-hidden="true" className="flex-none font-display text-lead">
        {formatKg(row.kg)} kg
      </span>
    </>
  );
  return (
    <li className={cn("animate-slide-up", stagger(index + 4))}>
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
          className={cn("press cursor-pointer", box)}
        >
          {body}
        </button>
      )}
    </li>
  );
}
