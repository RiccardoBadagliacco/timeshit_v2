import type { SeasonOut } from "@/lib/api/types";

export type SeasonKind = "current" | "archive" | "upcoming";

export interface SeasonContextValue {
  season: number;
  /** The selected season as the API describes it (start and end instants). */
  info: SeasonOut;
  seasons: readonly SeasonOut[];
  kind: SeasonKind;
  /** Server decision for the selected season: write actions must be hidden or disabled when false. */
  isWritable: boolean;
  isArchive: boolean;
  setSeason(year: number): void;
}
