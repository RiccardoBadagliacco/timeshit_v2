import { romeToday } from "@/lib/romeTime";
import type { SeasonOut } from "@/lib/api/types";
import type { SeasonKind } from "../types";

const DAY_MS = 86_400_000;

const DAY_MONTH = new Intl.DateTimeFormat("it-IT", { timeZone: "Europe/Rome", day: "numeric", month: "long" });
const DAY_MONTH_YEAR = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  day: "numeric",
  month: "long",
  year: "numeric",
});

// Whole Rome calendar days since 1970-01-01: differences between two of them are exact day counts, DST included.
function romeDayNumber(instant: number): number {
  const { year, month, day } = romeToday(instant);
  return Date.UTC(year, month - 1, day) / DAY_MS;
}

export interface SeasonInfo {
  description: string;
  /** Share of the season already played, 0 to 1. */
  elapsed: number;
}

function inDays(days: number): string {
  if (days === 1) return "domani";
  return `tra ${days} giorni`;
}

// starts_at is the first instant of the season and ends_at the first instant after it (exclusive), both read in Rome time.
export function describeSeason(season: SeasonOut, kind: SeasonKind, now: number): SeasonInfo {
  const startsAt = Date.parse(season.starts_at);
  const endsAt = Date.parse(season.ends_at);
  if (Number.isNaN(startsAt) || Number.isNaN(endsAt)) return { description: "", elapsed: 0 };

  const firstDay = romeDayNumber(startsAt);
  const total = romeDayNumber(endsAt) - firstDay;

  if (kind === "upcoming") {
    const wait = Math.max(firstDay - romeDayNumber(now), 1);
    return { description: `Si apre il ${DAY_MONTH.format(startsAt)} · ${inDays(wait)}`, elapsed: 0 };
  }

  const lastInstant = endsAt - 1;
  if (kind === "archive") {
    const sameYear = romeToday(startsAt).year === romeToday(lastInstant).year;
    const from = sameYear ? DAY_MONTH.format(startsAt) : DAY_MONTH_YEAR.format(startsAt);
    return { description: `Dal ${from} al ${DAY_MONTH_YEAR.format(lastInstant)}`, elapsed: 1 };
  }

  const day = Math.min(Math.max(romeDayNumber(now) - firstDay + 1, 1), total);
  return {
    description: `Giorno ${day} di ${total} · finisce il ${DAY_MONTH.format(lastInstant)}`,
    elapsed: total > 0 ? day / total : 0,
  };
}
