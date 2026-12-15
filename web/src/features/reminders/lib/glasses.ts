import { GLASS_ML } from "@/features/wc/hooks/useAddWater";

const MAX_GLASSES = 24;
const LITRES = new Intl.NumberFormat("it-IT", { maximumFractionDigits: 2 });

// Goal used for the paused card, when the API has no running season to ask.
export const FALLBACK_GOAL_ML = 2000;

/** How many glasses the goal is made of: 2000 ml is 8. */
export function glassesInGoal(goalMl: number): number {
  return Math.min(MAX_GLASSES, Math.max(1, Math.ceil(goalMl / GLASS_ML)));
}

/** "2 litri", "1 litro", "1,5 litri". */
export function goalText(goalMl: number): string {
  const litres = goalMl / 1000;
  return `${LITRES.format(litres)} ${litres === 1 ? "litro" : "litri"}`;
}
