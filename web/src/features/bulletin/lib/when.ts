import { formatHour } from "@/features/wrapped/lib/format";
import { sharePercent } from "./format";
import type { BarRow } from "./breakdown";

const TOP_HOURS = 6;
const CHART_MAX_PX = 52;
const CHART_STUB_PX = 2;

export type HourRow = Pick<BarRow, "key" | "label" | "n" | "percent" | "width" | "tone">;

/** The six busiest hours (an earlier hour wins a tie), then everything else in one closing row. */
export function hourRows(hours: readonly number[]): HourRow[] {
  const total = hours.reduce((sum, n) => sum + n, 0);
  const ranked = hours
    .map((n, hour) => ({ n, hour }))
    .filter((slot) => slot.n > 0)
    .sort((a, b) => b.n - a.n || a.hour - b.hour);
  const width = (n: number) => (total > 0 ? Math.max(2, Math.round((n / total) * 100)) : 2);

  const rows: HourRow[] = ranked.slice(0, TOP_HOURS).map(({ n, hour }, index) => ({
    key: `h${hour}`,
    label: formatHour(hour),
    n,
    percent: sharePercent(n, total),
    width: width(n),
    tone: index === 0 ? "sun" : "sky",
  }));
  const rest = ranked.slice(TOP_HOURS).reduce((sum, slot) => sum + slot.n, 0);
  if (rest > 0) {
    rows.push({ key: "rest", label: "Altre ore", n: rest, percent: sharePercent(rest, total), width: width(rest), tone: "line" });
  }
  return rows;
}

/** "7–9: il 52% delle sedute" */
export function peakWindowText(window: { start_hour: number; end_hour: number; pct: number }): string {
  return `${window.start_hour}–${window.end_hour}: il ${window.pct}% delle sedute`;
}

export const WEEKDAY_LETTERS = ["L", "M", "M", "G", "V", "S", "D"] as const;

const WEEKDAY_NAMES = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"] as const;

// One line per weekday, in the voice of the rest of the app: it is said about the day that holds most sessions.
const WEEKDAY_CAPTIONS = [
  "Il lunedì smaltisci il weekend",
  "Il martedì rimetti in sesto il sistema",
  "Il mercoledì tieni il ritmo da crociera",
  "Il giovedì il motore è già caldo",
  "Il venerdì ti liberi prima del weekend",
  "Il sabato non hai fretta",
  "La domenica il trono è tutto tuo",
] as const;

export interface WeekdayBar {
  key: string;
  letter: string;
  n: number;
  /** Height of the bar in px: the busiest day takes the full chart. */
  height: number;
  top: boolean;
}

export interface WeekdayChart {
  bars: WeekdayBar[];
  /** Null while no day has a session. */
  caption: string | null;
  /** The numbers read out for the chart, which is a picture to a screen reader. */
  description: string;
}

export function weekdayChart(weekdays: readonly number[]): WeekdayChart {
  const max = Math.max(0, ...weekdays);
  const topIndex = max > 0 ? weekdays.indexOf(max) : -1;
  const bars = WEEKDAY_LETTERS.map((letter, index): WeekdayBar => {
    const n = weekdays[index] ?? 0;
    return {
      key: WEEKDAY_NAMES[index] ?? letter,
      letter,
      n,
      height: max > 0 && n > 0 ? Math.max(CHART_STUB_PX, Math.round((n / max) * CHART_MAX_PX)) : CHART_STUB_PX,
      top: index === topIndex,
    };
  });
  return {
    bars,
    caption: topIndex >= 0 ? (WEEKDAY_CAPTIONS[topIndex] ?? null) : null,
    description: `Sedute per giorno, da lunedì a domenica: ${bars.map((bar) => bar.n).join(", ")}`,
  };
}
