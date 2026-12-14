import type { AchievementOut } from "../types";

export type TrophyState = "done" | "secret" | "soon" | "progress" | "locked";

// A hidden trophy that is still locked arrives masked from the API: it is never revealed, only shown as a mystery.
export function trophyState(trophy: AchievementOut): TrophyState {
  if (trophy.unlocked) return "done";
  if (trophy.hidden) return "secret";
  if (!trophy.supported) return "soon";
  return trophy.progress ? "progress" : "locked";
}
