import { daysText, formatInteger, formatPercent } from "@/features/wrapped/lib/format";
import { formatDayMonth } from "@/lib/format";

const TWO_DECIMALS = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const WEEKDAY = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", weekday: "long" });
const MONTH = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", month: "long" });

function parts(isoDate: string): { year: number; month: number; day: number } {
  const [year = 0, month = 1, day = 1] = isoDate.split("-").map(Number);
  return { year, month, day };
}

function utc(isoDate: string): number {
  const { year, month, day } = parts(isoDate);
  return Date.UTC(year, month - 1, day);
}

/** "0,84": the per-day average always shows two decimals, like the design. */
export function formatPerDay(value: number): string {
  return TWO_DECIMALS.format(value);
}

/** "72%": a whole percent. */
export function wholePercent(part: number, total: number): string {
  return total > 0 ? `${Math.round((part / total) * 100)}%` : "0%";
}

/** "95,6%": the share rows use one decimal and drop a trailing ",0". */
export function sharePercent(part: number, total: number): string {
  return total > 0 ? formatPercent((part / total) * 100) : "0%";
}

/** "1 gen – 14 dic": the period of the bulletin from the API's two calendar days. */
export function periodText(from: string, to: string): string {
  return `${formatDayMonth(from)} – ${formatDayMonth(to)}`;
}

/** "Mercoledì 11": the day of the gap, capitalised like a sentence start. */
export function gapDay(isoDate: string): string {
  const name = WEEKDAY.format(utc(isoDate));
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${parts(isoDate).day}`;
}

/** "7–12 dicembre", "16 marzo" or "28 nov – 3 dic": the span of days spent in a city. */
export function dateRange(first: string, last: string): string {
  if (first === last) return `${parts(first).day} ${MONTH.format(utc(first))}`;
  const from = parts(first);
  const to = parts(last);
  if (from.year === to.year && from.month === to.month) return `${from.day}–${to.day} ${MONTH.format(utc(last))}`;
  return `${formatDayMonth(first)} – ${formatDayMonth(last)}`;
}

export function plural(count: number, one: string, many: string): string {
  return count === 1 ? `1 ${one}` : `${formatInteger(count)} ${many}`;
}

export { daysText, formatInteger };
