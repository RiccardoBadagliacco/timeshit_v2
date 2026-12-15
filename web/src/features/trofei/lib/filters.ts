import type { AchievementOut } from "../types";

export type TrophyFilter = "all" | "done" | "todo";

export const FILTERS: readonly { id: TrophyFilter; label: string; param: string }[] = [
  { id: "all", label: "Tutti", param: "tutti" },
  { id: "done", label: "Sbloccati", param: "fatti" },
  { id: "todo", label: "Da fare", param: "da-fare" },
];

export const FILTER_PARAM = "filtro";

export function filterFromParam(raw: string | null): TrophyFilter {
  return FILTERS.find((filter) => filter.param === raw)?.id ?? "all";
}

export function filterParam(filter: TrophyFilter): string {
  return FILTERS.find((candidate) => candidate.id === filter)?.param ?? "tutti";
}

export function matchesFilter(trophy: AchievementOut, filter: TrophyFilter): boolean {
  if (filter === "all") return true;
  return filter === "done" ? trophy.unlocked : !trophy.unlocked;
}

export function countByFilter(trophies: readonly AchievementOut[], filter: TrophyFilter): number {
  return trophies.filter((trophy) => matchesFilter(trophy, filter)).length;
}
