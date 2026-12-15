// Everything tied to a season starts with ["season", year] so a season switch can never serve
// another season's data; only the catalogue of seasons and the reminder switches are not.
export const queryKeys = {
  seasons: () => ["seasons"] as const,
  season: (season: number) => ["season", season] as const,
  me: (season: number) => ["season", season, "me"] as const,
  config: (season: number) => ["season", season, "config"] as const,
  entryDays: (season: number, month: number) => ["season", season, "entries", "days", month] as const,
  entries: (season: number, month: number) => ["season", season, "entries", "list", month] as const,
  allEntries: (season: number) => ["season", season, "entries"] as const,
  lastEntry: (season: number) => ["season", season, "entries", "last"] as const,
  achievements: (season: number) => ["season", season, "achievements"] as const,
  waterToday: (season: number) => ["season", season, "water", "today"] as const,
  arena: (season: number) => ["season", season, "arena"] as const,
  duel: (season: number, opponent: string) => ["season", season, "arena", "duel", opponent] as const,
  wrapped: (season: number) => ["season", season, "wrapped"] as const,
  geo: (season: number, scope: "mine" | "all") => ["season", season, "geo", scope] as const,
  allGeo: (season: number) => ["season", season, "geo"] as const,
  feed: (season: number) => ["season", season, "feed"] as const,
  bulletin: (season: number) => ["season", season, "bulletin"] as const,
  reminders: () => ["reminders"] as const,
  challenge: (season: number) => ["season", season, "challenge"] as const,
  challengeWeeks: (season: number) => ["season", season, "challenge", "weeks"] as const,
};
