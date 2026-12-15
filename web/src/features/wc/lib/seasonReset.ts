import type { ArenaOut, MeOut } from "@/lib/api/types";
import { formatKg } from "@/lib/format";

const MINUTE_MS = 60_000;
const HOUR_MS = 60 * MINUTE_MS;
const DAY_MS = 24 * HOUR_MS;

const DAY_MONTH = new Intl.DateTimeFormat("it-IT", { timeZone: "Europe/Rome", day: "numeric", month: "long" });
const CLOCK = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

export interface Countdown {
  days: number;
  hours: number;
  minutes: number;
}

/** Time left to a season's first instant, split like a clock; never negative. */
export function countdownTo(startsAt: number, now: number): Countdown {
  const left = Math.max(startsAt - now, 0);
  return {
    days: Math.floor(left / DAY_MS),
    hours: Math.floor((left % DAY_MS) / HOUR_MS),
    minutes: Math.floor((left % HOUR_MS) / MINUTE_MS),
  };
}

export function plural(count: number, one: string, many: string): string {
  return count === 1 ? one : many;
}

export interface SeasonHandover {
  /** "31 dicembre": the day the running season closes. */
  closingDay: string;
  /** "23:59": its last minute. */
  closingTime: string;
  /** "1 gennaio": the day the next season opens, from zero. */
  openingDay: string;
}

// The running season ends where the next one starts (exclusive instant), so its last minute is one minute earlier. Both read in Rome time.
export function seasonHandover(nextStartsAt: number): SeasonHandover {
  const lastMinute = nextStartsAt - MINUTE_MS;
  return {
    closingDay: DAY_MONTH.format(lastMinute),
    closingTime: CLOCK.format(lastMinute),
    openingDay: DAY_MONTH.format(nextStartsAt),
  };
}

/** Every season restarts from zero: what stays is the closing season, readable from the archive. */
export function keptItems(previousYear: number, me: MeOut | undefined): string[] {
  const trophies = me?.achievements_unlocked ?? 0;
  let trophyLine = `I trofei del ${previousYear}`;
  if (trophies === 1) trophyLine = `Il trofeo del ${previousYear}`;
  else if (trophies > 1) trophyLine = `I ${trophies} trofei del ${previousYear}`;
  return [`Il Diario ${previousYear}`, trophyLine, `Il Wrapped ${previousYear}`];
}

/** Rank badge and sentence of the "Cornice di stagione" card, about the running season's podium. */
export function frameSummary(arena: ArenaOut, current: number): { badge: string; description: string } {
  const frame = `Chi chiude sul podio ${current} si prende la gloria eterna nell'archivio.`;
  if (arena.rank === null) {
    return { badge: "–", description: `Non sei in classifica nel ${current}: la gloria eterna va a chi sale sul podio.` };
  }
  const badge = `#${arena.rank}`;
  if (arena.podium_gap_kg === null) return { badge, description: `${frame} Sei sul podio: tieni la posizione.` };
  return { badge, description: `${frame} Ti mancano ${formatKg(arena.podium_gap_kg)} kg al bronzo.` };
}
