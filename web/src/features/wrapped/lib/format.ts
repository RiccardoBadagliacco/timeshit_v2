const KG = new Intl.NumberFormat("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const DECIMAL = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 1 });
const INTEGER = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 0 });
const DAY = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", day: "numeric", month: "short" });
const MONTH = new Intl.DateTimeFormat("it-IT", { timeZone: "UTC", month: "long" });

export function formatKg(kg: number): string {
  return `${KG.format(kg)} kg`;
}

/** AnimatedNumber counts whole numbers, so weights travel through it as hundredths of a kg. */
export function formatCentiKg(centiKg: number): string {
  return formatKg(centiKg / 100);
}

export function toCentiKg(kg: number): number {
  return Math.round(kg * 100);
}

export function formatInteger(value: number): string {
  return INTEGER.format(value);
}

export function formatDecimal(value: number): string {
  return DECIMAL.format(value);
}

export function formatPercent(value: number): string {
  return `${DECIMAL.format(value)}%`;
}

export function sessionsText(count: number): string {
  return count === 1 ? "1 seduta" : `${INTEGER.format(count)} sedute`;
}

export function daysText(count: number): string {
  return count === 1 ? "1 giorno" : `${INTEGER.format(count)} giorni`;
}

/** "12 ago" from the API's local date (YYYY-MM-DD): the calendar day is already Rome's, so no time zone is applied. */
export function formatDay(isoDate: string): string {
  const [year = 0, month = 1, day = 1] = isoDate.split("-").map(Number);
  return DAY.format(Date.UTC(year, month - 1, day)).replace(".", "");
}

export function formatMonth(month: number): string {
  const name = MONTH.format(Date.UTC(2000, month - 1, 1));
  return name.charAt(0).toUpperCase() + name.slice(1);
}

export function formatHour(hour: number): string {
  return `${String(hour).padStart(2, "0")}:00`;
}
