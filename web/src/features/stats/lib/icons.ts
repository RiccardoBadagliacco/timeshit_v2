import { ICON_PATHS } from "@/components/ui/iconPaths";

// Stroke icons on the 24x24 grid of `ICON_PATHS`: one per tile of the totals and per record.
export const STATS_ICONS = {
  mass: "M6 20h12l-2-11H8zM9 9a3 3 0 0 1 6 0",
  average: "M12 3v17M7 20h10M4 7h16M4 7l-3 6a3 3 0 0 0 6 0zM20 7l-3 6a3 3 0 0 0 6 0z",
  players: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2 20c0-3.5 3-5.5 7-5.5s7 2 7 5.5M16 4.3a3.5 3.5 0 0 1 0 6.4M18 14.8c2.3.6 4 2.3 4 5.2",
  days: ICON_PATHS.log,
  stack: "M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5",
  month: "M4 6h16v14H4zM4 10h16M8 3v5M16 3v5M8 17v-2M12 17v-4M16 17v-3",
  sunrise: "M3 19h18M6 19a6 6 0 0 1 12 0M12 5v3M5.6 9.6l1.6 1.6M18.4 9.6l-1.6 1.6",
  moon: "M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z",
  streak: ICON_PATHS.flame,
  trophy: ICON_PATHS.trofei,
} as const;

export type StatsIconKey = keyof typeof STATS_ICONS;

const RECORD_ICONS: Record<string, StatsIconKey> = {
  most_in_a_day: "stack",
  group_best_day: "players",
  best_month: "month",
  earliest: "sunrise",
  latest: "moon",
  longest_streak: "streak",
};

/** One icon per record code; a code the client has not drawn yet gets the trophy. */
export function recordIcon(code: string): StatsIconKey {
  return RECORD_ICONS[code] ?? "trophy";
}
