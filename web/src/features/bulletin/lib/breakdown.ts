import type { StepKey } from "@/features/wc/lib/choices";
import type { BulletinCountOut, ConfigOut } from "@/lib/api/types";
import { sharePercent } from "./format";

export type BarTone = "sun" | "sky" | "line";
export type BreakdownStep = Extract<StepKey, "consistency" | "size" | "shape">;

export interface BarRow {
  key: string;
  /** Null for the closing row that gathers what has no (known) code. */
  code: string | null;
  label: string;
  n: number;
  percent: string;
  /** Share of the group, 0-100, for the bar. */
  width: number;
  tone: BarTone;
}

const UNSPECIFIED_LABEL: Record<BreakdownStep, string> = {
  consistency: "Non indicata",
  size: "Non indicata",
  shape: "Non registrata",
};

function barWidth(n: number, total: number): number {
  return total > 0 ? Math.max(2, Math.round((n / total) * 100)) : 2;
}

/**
 * Rows of one breakdown: the codes the season config knows, in the API's order, then a single closing row for
 * everything without a code or with one the config does not list. Percentages are of the whole group.
 */
export function breakdownRows(
  step: BreakdownStep,
  items: readonly BulletinCountOut[],
  config: ConfigOut | undefined,
): BarRow[] {
  const labels = new Map<string, string>(config?.[step].map((item) => [item.code, item.label]));
  const live = items.filter((item) => item.n > 0);
  const total = live.reduce((sum, item) => sum + item.n, 0);

  const rows: BarRow[] = [];
  let unspecified = 0;
  for (const item of live) {
    if (item.code === null || (config && !labels.has(item.code))) {
      unspecified += item.n;
      continue;
    }
    rows.push({
      key: item.code,
      code: item.code,
      label: labels.get(item.code) ?? item.code,
      n: item.n,
      percent: sharePercent(item.n, total),
      width: barWidth(item.n, total),
      tone: rows.length === 0 ? "sun" : "sky",
    });
  }
  if (unspecified > 0) {
    rows.push({
      key: "unspecified",
      code: null,
      label: UNSPECIFIED_LABEL[step],
      n: unspecified,
      percent: sharePercent(unspecified, total),
      width: barWidth(unspecified, total),
      tone: "line",
    });
  }
  return rows;
}

export function groupTotal(rows: readonly BarRow[]): number {
  return rows.reduce((sum, row) => sum + row.n, 0);
}

function count(rows: readonly BarRow[], code: string): number {
  return rows.find((row) => row.code === code)?.n ?? 0;
}

/** "Sani principi: 95,6% normale": the share of regular sessions, with the same base as the bars. */
export function consistencyNote(rows: readonly BarRow[]): string | null {
  const normal = count(rows, "normale");
  return normal > 0 ? `Sani principi: ${sharePercent(normal, groupTotal(rows))} normale` : null;
}

/** "4 Boss in un anno": a closed season counts the whole year, a running one what is in so far. */
export function sizeNote(rows: readonly BarRow[], running: boolean): string | null {
  const boss = rows.find((row) => row.code === "boss");
  if (!boss) return null;
  return `${boss.n} ${boss.label} ${running ? "finora" : "in un anno"}`;
}

/** "Campo nuovo": the shape was added later, so most sessions have none. */
export function shapeNote(rows: readonly BarRow[]): string | null {
  const none = rows.find((row) => row.code === null)?.n ?? 0;
  return none * 2 > groupTotal(rows) ? "Campo nuovo: si registra da ora" : null;
}
