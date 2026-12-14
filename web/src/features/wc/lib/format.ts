import { formatRomeTime, romeToday, toIsoDate } from "@/lib/romeTime";

const STAMP = new Intl.DateTimeFormat("it-IT", {
  timeZone: "Europe/Rome",
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

const DAY = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", day: "numeric", month: "short" });

function part(parts: Intl.DateTimeFormatPart[], type: Intl.DateTimeFormatPartTypes): string {
  return parts.find((item) => item.type === type)?.value ?? "";
}

/** "GIO 12 NOV · 09:30", in Rome time. */
export function clockStamp(now: number): string {
  const parts = STAMP.formatToParts(now);
  const weekday = part(parts, "weekday").replace(".", "");
  const month = part(parts, "month").replace(".", "");
  return `${weekday} ${part(parts, "day")} ${month} · ${part(parts, "hour")}:${part(parts, "minute")}`.toUpperCase();
}

function shiftIso(iso: string, days: number): string {
  const [year = 0, month = 1, day = 1] = iso.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day + days));
  return toIsoDate(date.getUTCFullYear(), date.getUTCMonth() + 1, date.getUTCDate());
}

/** "OGGI 07:41", "IERI 07:41" or "9 NOV 07:41" for the last session badge. */
export function lastSessionStamp(localDate: string, occurredAt: string, now: number): string {
  const today = romeToday(now).iso;
  const time = formatRomeTime(occurredAt);
  if (localDate === today) return `OGGI ${time}`;
  if (localDate === shiftIso(today, -1)) return `IERI ${time}`;
  const [year = 0, month = 1, day = 1] = localDate.split("-").map(Number);
  return `${DAY.format(Date.UTC(year, month - 1, day)).replace(".", "").toUpperCase()} ${time}`;
}

const LITERS = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 });

export function formatLiters(ml: number): string {
  return `${LITERS.format(ml / 1000)} L`;
}

export function formatStopwatch(seconds: number): string {
  const safe = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(safe / 60)).padStart(2, "0")}:${String(safe % 60).padStart(2, "0")}`;
}
