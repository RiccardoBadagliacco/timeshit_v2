import type { RomeDate } from "@/lib/romeTime";

export const MONTH_PARAM = "month";

export interface MonthRange {
  min: number;
  max: number;
}

// A season spans January to December of its year, but nobody has logs in the future:
// the running season stops at the current month, a past one shows the whole year
// and a season that has not started yet only its first month.
export function monthRange(season: number, today: RomeDate): MonthRange {
  if (season < today.year) return { min: 1, max: 12 };
  if (season === today.year) return { min: 1, max: today.month };
  return { min: 1, max: 1 };
}

// The newest month of the range is also the default: the current month, or December of a past season.
export function resolveMonth(raw: string | null, range: MonthRange): number {
  if (raw === null || !/^\d{1,2}$/.test(raw)) return range.max;
  const month = Number(raw);
  if (month < range.min || month > range.max) return range.max;
  return month;
}
