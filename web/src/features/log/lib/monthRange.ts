import type { SeasonOut } from "@/lib/api/types";
import { romeToday, type RomeDate } from "@/lib/romeTime";

export const MONTH_PARAM = "month";

export interface MonthRange {
  min: number;
  max: number;
}

type SeasonSpan = Pick<SeasonOut, "year" | "starts_at" | "ends_at">;

function romeDateAt(time: number): RomeDate | null {
  return Number.isNaN(time) ? null : romeToday(time);
}

// The diary shows the months of calendar year `season.year` that the season really covers, read from
// its starts_at/ends_at in Rome time (ends_at is exclusive). Nobody has logs in the future either:
// the running season stops at the current month, a finished one shows up to its last month and a
// season that has not started yet only its first month.
export function monthRange(season: SeasonSpan, today: RomeDate): MonthRange {
  const { year } = season;
  const first = romeDateAt(Date.parse(season.starts_at));
  const last = romeDateAt(Date.parse(season.ends_at) - 1);

  let min = 1;
  if (first !== null && first.year === year) min = first.month;
  else if (first !== null && first.year > year) min = 12;

  let covered = 12;
  if (last !== null && last.year === year) covered = last.month;
  else if (last !== null && last.year < year) covered = 1;

  let reached = 12;
  if (today.year === year) reached = today.month;
  else if (today.year < year) reached = 1;

  return { min, max: Math.max(min, Math.min(covered, reached)) };
}

// The newest month of the range is also the default: the current month, or the last one of a past season.
export function resolveMonth(raw: string | null, range: MonthRange): number {
  if (raw === null || !/^\d{1,2}$/.test(raw)) return range.max;
  const month = Number(raw);
  if (month < range.min || month > range.max) return range.max;
  return month;
}
