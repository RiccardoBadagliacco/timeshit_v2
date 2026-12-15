import { glyphFor } from "@/features/wc/lib/glyphs";
import { labelOf, type StepKey } from "@/features/wc/lib/choices";
import type { ConfigOut } from "@/lib/api/types";
import type { DistributionOut } from "../types";
import { formatShare } from "./format";

export type BarTone = "sun" | "sky";

export interface DistributionRow {
  code: string;
  label: string;
  count: number;
  percent: string;
  /** Share of the top row, 0-100: the bars compare the codes with each other, the text gives the share. */
  width: number;
  tone: BarTone;
  glyph: ReturnType<typeof glyphFor>;
}

const MIN_WIDTH = 2;

/** Rows of one breakdown in the API's order (most used first), labelled with the season config; an unknown code stays as it is. */
export function distributionRows(step: StepKey, items: readonly DistributionOut[], config: ConfigOut | undefined): DistributionRow[] {
  const live = items.filter((item) => item.count > 0);
  const top = Math.max(0, ...live.map((item) => item.count));
  return live.map((item, index) => ({
    code: item.code,
    label: labelOf(config, step, item.code) ?? item.code,
    count: item.count,
    percent: formatShare(item.pct),
    width: top > 0 ? Math.max(MIN_WIDTH, Math.round((item.count / top) * 100)) : MIN_WIDTH,
    tone: index === 0 ? "sun" : "sky",
    glyph: glyphFor(step, item.code, index),
  }));
}
