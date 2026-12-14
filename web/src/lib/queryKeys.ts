// Everything tied to a season starts with ["season", year] so a season switch can never serve
// another season's data; only the catalogue of seasons itself is season-independent.
export const queryKeys = {
  seasons: () => ["seasons"] as const,
  season: (season: number) => ["season", season] as const,
  me: (season: number) => ["season", season, "me"] as const,
  config: (season: number) => ["season", season, "config"] as const,
  entryDays: (season: number, month: number) => ["season", season, "entries", "days", month] as const,
  entries: (season: number, month: number) => ["season", season, "entries", "list", month] as const,
  achievements: (season: number) => ["season", season, "achievements"] as const,
};
