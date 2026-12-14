import type { RomeDate } from "@/lib/romeTime";
import type { EntryDays } from "@/lib/api/types";

// Today when it falls in the shown month, otherwise the last day that has logs.
export function defaultDate(
  season: number,
  month: number,
  today: RomeDate,
  days: EntryDays["days"],
): string | null {
  if (today.year === season && today.month === month) return today.iso;
  let latest: string | null = null;
  for (const day of days) {
    if (day.count > 0 && (latest === null || day.date > latest)) latest = day.date;
  }
  return latest;
}
