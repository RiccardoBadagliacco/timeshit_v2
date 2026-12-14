import type { AchievementOut } from "../types";

export type TrophyFilter = "all" | "done" | "todo";

export const FILTERS: readonly { id: TrophyFilter; label: string }[] = [
  { id: "all", label: "Tutti" },
  { id: "done", label: "Sbloccati" },
  { id: "todo", label: "Da fare" },
];

export function matchesFilter(trophy: AchievementOut, filter: TrophyFilter): boolean {
  if (filter === "all") return true;
  return filter === "done" ? trophy.unlocked : !trophy.unlocked;
}

export function countByFilter(trophies: readonly AchievementOut[], filter: TrophyFilter): number {
  return trophies.filter((trophy) => matchesFilter(trophy, filter)).length;
}
