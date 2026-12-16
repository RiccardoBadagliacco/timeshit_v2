import { formatHour } from "@/features/wrapped/lib/format";
import type { StatsMonthOut } from "../types";
import { formatInteger, monthShort } from "./format";

// The charts are drawn in a 312-unit-wide box, which is the room a card leaves on a 375px phone, and scale with the card.
export const CHART_WIDTH = 312;
const TOP_PAD = 15;
const PLOT_HEIGHT = 84;
const AXIS_HEIGHT = 19;
export const CHART_HEIGHT = TOP_PAD + PLOT_HEIGHT + AXIS_HEIGHT;
export const BASELINE = TOP_PAD + PLOT_HEIGHT;
export const AXIS_Y = BASELINE + 14;
export const VALUE_GAP = 4;
const MAX_SLOT = 52;
const BAR_SHARE = 0.72;
const STUB = 2;
const VALUES_UP_TO = 12;

export interface ChartInput {
  key: string;
  value: number;
  /** The label under the bar; null leaves it blank. */
  axis: string | null;
}

export interface ChartBar {
  key: string;
  x: number;
  y: number;
  width: number;
  height: number;
  /** Centre of the slot, where the labels hang. */
  centre: number;
  axis: string | null;
  /** The number above the bar: all of them on a short chart, only the peak on a long one. */
  value: string | null;
  top: boolean;
  empty: boolean;
}

/** Bars of one chart: the tallest takes the whole plot, an empty slot keeps a stub so the axis stays readable. */
export function layoutBars(inputs: readonly ChartInput[]): ChartBar[] {
  const count = Math.max(inputs.length, 1);
  const max = Math.max(0, ...inputs.map((input) => input.value));
  const topIndex = max > 0 ? inputs.findIndex((input) => input.value === max) : -1;
  const slot = Math.min(CHART_WIDTH / count, MAX_SLOT);
  const left = (CHART_WIDTH - slot * inputs.length) / 2;
  const width = slot * BAR_SHARE;
  const allValues = inputs.length <= VALUES_UP_TO;
  return inputs.map((input, index) => {
    const height = max > 0 && input.value > 0 ? Math.max(STUB, Math.round((input.value / max) * PLOT_HEIGHT)) : STUB;
    const x = left + index * slot + (slot - width) / 2;
    const top = index === topIndex;
    return {
      key: input.key,
      x: round(x),
      y: BASELINE - height,
      width: round(width),
      height,
      centre: round(left + index * slot + slot / 2),
      axis: input.axis,
      value: input.value > 0 && (allValues || top) ? formatInteger(input.value) : null,
      top,
      empty: input.value <= 0,
    };
  });
}

function round(value: number): number {
  return Math.round(value * 100) / 100;
}

const WEEKDAY_NAMES = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"] as const;
export const WEEKDAY_LETTERS = ["L", "M", "M", "G", "V", "S", "D"] as const;
const AXIS_EVERY_HOURS = 3;

export function hourInputs(byHour: readonly number[]): ChartInput[] {
  return byHour.map((value, hour) => ({
    key: `h${hour}`,
    value,
    axis: hour % AXIS_EVERY_HOURS === 0 ? String(hour) : null,
  }));
}

export function weekdayInputs(byWeekday: readonly number[]): ChartInput[] {
  return WEEKDAY_LETTERS.map((letter, index) => ({ key: WEEKDAY_NAMES[index] ?? letter, value: byWeekday[index] ?? 0, axis: letter }));
}

export function monthInputs(months: readonly StatsMonthOut[]): ChartInput[] {
  return months.map((month) => ({ key: month.month, value: month.logs, axis: monthShort(month.month) }));
}

const TOP_HOURS = 3;

/** What the hour chart says, for a screen reader: the peak and the busiest hours. */
export function hoursDescription(byHour: readonly number[]): string {
  const total = byHour.reduce((sum, n) => sum + n, 0);
  const ranked = byHour
    .map((n, hour) => ({ n, hour }))
    .filter((slot) => slot.n > 0)
    .sort((a, b) => b.n - a.n || a.hour - b.hour);
  const peak = ranked[0];
  if (!peak) return "Log per ora del giorno: nessun log.";
  const busiest = ranked
    .slice(0, TOP_HOURS)
    .map((slot) => `${formatHour(slot.hour)} (${formatInteger(slot.n)})`)
    .join(", ");
  return `Log per ora del giorno, ora di Roma. Picco alle ${formatHour(peak.hour)} con ${formatInteger(peak.n)} log su ${formatInteger(total)}. Ore più attive: ${busiest}.`;
}

/** "Picco alle 08:00" for the chart caption; null while nothing is logged. */
export function peakHourText(byHour: readonly number[]): string | null {
  const max = Math.max(0, ...byHour);
  return max > 0 ? `Picco alle ${formatHour(byHour.indexOf(max))}` : null;
}

export function weekdayDescription(byWeekday: readonly number[]): string {
  const values = WEEKDAY_NAMES.map((name, index) => `${name} ${formatInteger(byWeekday[index] ?? 0)}`).join(", ");
  return `Log per giorno della settimana: ${values}.`;
}

/** "Il giorno più attivo è il lunedì"; null while nothing is logged. */
export function peakWeekdayText(byWeekday: readonly number[]): string | null {
  const max = Math.max(0, ...byWeekday);
  const day = max > 0 ? WEEKDAY_NAMES[byWeekday.indexOf(max)] : undefined;
  return day ? `Più attivo: ${day}` : null;
}

export function monthsDescription(months: readonly StatsMonthOut[]): string {
  if (months.length === 0) return "Log per mese: nessun log.";
  const values = months.map((month) => `${monthShort(month.month)} ${formatInteger(month.logs)}`).join(", ");
  return `Log per mese: ${values}.`;
}

/** "Più attivo: dicembre" for the caption of the monthly chart; null while nothing is logged. */
export function peakMonthText(months: readonly StatsMonthOut[]): string | null {
  const max = Math.max(0, ...months.map((month) => month.logs));
  const peak = max > 0 ? months.find((month) => month.logs === max) : undefined;
  return peak ? `Più attivo: ${monthShort(peak.month)}` : null;
}
