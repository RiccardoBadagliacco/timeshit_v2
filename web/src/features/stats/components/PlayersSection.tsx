import { PlayerAvatar } from "@/features/arena/components/PlayerAvatar";
import { Bar } from "@/features/bulletin/components/Bar";
import { formatDayMonth, formatKg, playerName } from "@/lib/format";
import { formatInteger, formatRate, formatShare, logsText, playersText } from "../lib/format";
import type { StatsPlayerOut } from "../types";
import { StatsSection } from "./StatsSection";

interface PlayersSectionProps {
  players: readonly StatsPlayerOut[];
  index: number;
}

function details(player: StatsPlayerOut): string {
  const parts = [`${formatKg(player.kg)} kg`, `${formatRate(player.logs_per_day)} al giorno`];
  if (player.streak_max > 0) parts.push(`serie ${formatInteger(player.streak_max)}`);
  parts.push(`${formatShare(player.normal_pct)} normale`);
  if (player.last_log) parts.push(`ultimo ${formatDayMonth(player.last_log)}`);
  return parts.join(" · ");
}

export function PlayersSection({ players, index }: PlayersSectionProps) {
  const top = Math.max(1, ...players.map((player) => player.logs));
  return (
    <StatsSection title="Giocatori" aside={playersText(players.length)} index={index}>
      <ol aria-label="Giocatori per numero di log" className="m-0 flex list-none flex-col gap-3 p-0">
        {players.map((player, position) => (
          <li key={player.user.handle} className="grid grid-cols-[22px_32px_minmax(0,1fr)] items-start gap-x-2 gap-y-1">
            <span aria-hidden="true" className="pt-1.5 text-center font-display text-lead leading-none text-mute">
              {position + 1}
            </span>
            <PlayerAvatar player={player.user} />
            <div className="flex min-w-0 flex-col gap-1">
              <div className="flex items-baseline justify-between gap-2">
                <span className="min-w-0 truncate text-lead font-black">{playerName(player.user)}</span>
                <span className="flex-none text-right font-display text-lead leading-none">
                  {logsText(player.logs)} <span className="text-label font-black text-mute">{formatShare(player.share_pct)}</span>
                </span>
              </div>
              <Bar width={(player.logs / top) * 100} tone={position === 0 ? "sun" : "sky"} />
              <p className="m-0 text-label leading-[1.35] font-bold text-mute">{details(player)}</p>
            </div>
          </li>
        ))}
      </ol>
    </StatsSection>
  );
}
