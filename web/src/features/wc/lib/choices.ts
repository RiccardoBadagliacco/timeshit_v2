import type { CategoryOut, ConfigOut } from "@/lib/api/types";

export type StepKey = "consistency" | "size" | "shape" | "location";

export const STEP_ORDER: readonly StepKey[] = ["consistency", "size", "shape", "location"];

export const STEP_TITLES: Record<StepKey, string> = {
  consistency: "Consistenza",
  size: "Quantità",
  shape: "Forma",
  location: "Location",
};

/** Where the user said they are at home: a position is never attached there. */
export const HOME_LOCATION = "casa";

export interface Choice {
  code: string;
  label: string;
}

export function choicesOf(config: ConfigOut, step: StepKey): Choice[] {
  const items: readonly CategoryOut[] = config[step];
  return items.map(({ code, label }) => ({ code, label }));
}

export function labelOf(config: ConfigOut | undefined, step: StepKey, code: string | null): string | null {
  if (code === null) return null;
  return config?.[step].find((item) => item.code === code)?.label ?? code;
}
