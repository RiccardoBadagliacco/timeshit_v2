import { formatInteger } from "@/features/wrapped/lib/format";
import { formatDayMonth } from "@/lib/format";

const PER_DAY = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const PERCENT = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 0, maximumFractionDigits: 1 });
const MONTH_SHORT = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", month: "short" });
const MONTH_LONG = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", month: "long" });

export { formatInteger };

/** "0,84": per-day rates always show two decimals, like the Bollettino. */
export function formatRate(value: number): string {
  return PER_DAY.format(value);
}

/** "42,1%": one decimal, and no ",0" when the share is whole. */
export function formatShare(percent: number): string {
  return `${PERCENT.format(percent)}%`;
}

/** "1 log", "293 log": the word does not change. */
export function logsText(count: number): string {
  return `${formatInteger(count)} log`;
}

/** "Dati al 14 dic": the day of the last log of the season. */
export function asOfText(asOf: string): string {
  return `Dati al ${formatDayMonth(asOf)}`;
}

/** "5 giocatori" */
export function playersText(count: number): string {
  return count === 1 ? "1 giocatore" : `${formatInteger(count)} giocatori`;
}

function monthDate(month: string): number {
  const [year = 0, number = 1] = month.split("-").map(Number);
  return Date.UTC(year, number - 1, 1);
}

/** "gen" from "2026-01": the axis label of a month. */
export function monthShort(month: string): string {
  return MONTH_SHORT.format(monthDate(month)).replace(".", "");
}

/** "Dicembre 2026" from "2026-12", or from any day of it. */
export function monthLong(month: string): string {
  const name = MONTH_LONG.format(monthDate(month.slice(0, 7)));
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${month.slice(0, 4)}`;
}
