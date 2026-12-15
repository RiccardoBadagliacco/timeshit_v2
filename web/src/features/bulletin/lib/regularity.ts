import type { BulletinStreakOut, RegularityOut } from "@/lib/api/types";
import type { SeasonKind } from "@/features/season/types";
import { formatDayMonth } from "@/lib/format";
import { daysText, gapDay, plural } from "./format";

/** The streak line under the gauge: a gap in the window restarts it, otherwise it is still running (or, in a closed season, it stopped). */
export function streakText(streak: BulletinStreakOut, kind: SeasonKind): string {
  const record = daysText(streak.record);
  if (streak.last_gap) {
    return `${gapDay(streak.last_gap)} salto a vuoto: la streak è ripartita da zero. Il tuo record resta ${record}.`;
  }
  if (kind === "archive") return `La streak si è fermata a ${daysText(streak.current)}. Il tuo record è ${record}.`;
  if (streak.current === 0) {
    return streak.record === 0
      ? "Nessuna streak ancora: la prima seduta la fa partire."
      : `Nessuna streak in corso. Il tuo record è ${record}.`;
  }
  return `Streak di ${daysText(streak.current)} in corso. Il tuo record è ${record}.`;
}

/** "Da lunedì a oggi: 5 log in 3 giorni su 4." The window of a closed season is its last week. */
export function regularityCaption(regularity: RegularityOut, kind: SeasonKind): string {
  const window =
    kind === "archive" ? `Ultima settimana, ${formatDayMonth(regularity.week_from)} – ${formatDayMonth(regularity.week_to)}` : "Da lunedì a oggi";
  const counted = `${regularity.entries} log in ${plural(regularity.active_days, "giorno", "giorni")} su ${regularity.days_counted}`;
  return `${window}: ${counted}.`;
}
