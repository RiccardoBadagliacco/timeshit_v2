// The game runs on Europe/Rome calendar days regardless of where the device is.
const ROME_TZ = "Europe/Rome";

export interface RomeDate {
  year: number;
  month: number;
  day: number;
  /** YYYY-MM-DD, the same shape as the API's local_date. */
  iso: string;
}

const DATE_FORMAT = new Intl.DateTimeFormat("en-GB", {
  timeZone: ROME_TZ,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

const TIME_FORMAT = new Intl.DateTimeFormat("it-IT", {
  timeZone: ROME_TZ,
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

export function toIsoDate(year: number, month: number, day: number): string {
  return `${String(year).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

export function romeToday(now: number): RomeDate {
  const parts = Object.fromEntries(DATE_FORMAT.formatToParts(now).map((part) => [part.type, part.value]));
  const year = Number(parts.year);
  const month = Number(parts.month);
  const day = Number(parts.day);
  return { year, month, day, iso: toIsoDate(year, month, day) };
}

export function formatRomeTime(isoDateTime: string): string {
  const time = Date.parse(isoDateTime);
  return Number.isNaN(time) ? "--:--" : TIME_FORMAT.format(time);
}
