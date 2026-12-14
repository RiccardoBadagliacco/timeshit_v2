import type { AchievementCategory, AchievementOut } from "../types";
import { matchesFilter, type TrophyFilter } from "./filters";

const CATEGORIES: readonly { id: AchievementCategory; label: string }[] = [
  { id: "totals", label: "Totali" },
  { id: "consistency", label: "Consistenza" },
  { id: "size", label: "Dimensioni" },
  { id: "location", label: "Luoghi" },
  { id: "geo", label: "Esplorazione" },
  { id: "time", label: "Orari" },
  { id: "streak", label: "Streak" },
  { id: "combo", label: "Combo" },
  { id: "special", label: "Speciali" },
  { id: "secret", label: "Segreti" },
];

export interface TrophyGroup {
  category: AchievementCategory;
  label: string;
  /** Trophies of the category that pass the filter, in the season order. */
  items: readonly AchievementOut[];
  /** Counts cover the whole category, whatever the filter. */
  unlocked: number;
  total: number;
}

export function groupTrophies(trophies: readonly AchievementOut[], filter: TrophyFilter): TrophyGroup[] {
  const groups: TrophyGroup[] = [];
  for (const { id, label } of CATEGORIES) {
    const inCategory = trophies.filter((trophy) => trophy.category === id);
    const items = inCategory.filter((trophy) => matchesFilter(trophy, filter));
    if (items.length === 0) continue;
    groups.push({
      category: id,
      label,
      items,
      unlocked: inCategory.filter((trophy) => trophy.unlocked).length,
      total: inCategory.length,
    });
  }
  return groups;
}

export function categoryLabel(category: AchievementCategory): string {
  return CATEGORIES.find(({ id }) => id === category)?.label ?? category;
}
