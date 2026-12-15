import { STEP_ORDER, type StepKey } from "@/features/wc/lib/choices";
import type { CountOut, WrappedOut } from "../types";

export interface Favourite {
  step: StepKey;
  item: CountOut;
  /** Share among the sessions that specified this dimension (the shape, for one, is optional). */
  sharePct: number;
}

export function favouritesOf(data: WrappedOut): Favourite[] {
  const result: Favourite[] = [];
  for (const step of STEP_ORDER) {
    const item = data.favourites[step];
    if (!item) continue;
    const answered = data.breakdown[step].reduce((sum, entry) => sum + entry.count, 0);
    result.push({ step, item, sharePct: answered > 0 ? Math.round((item.count / answered) * 100) : 0 });
  }
  return result;
}
