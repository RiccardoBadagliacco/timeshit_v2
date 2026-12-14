import type { SeasonOut } from "@/lib/api/types";

export type SeasonKind = "current" | "archive" | "upcoming";

export interface SeasonContextValue {
  season: number;
  seasons: readonly SeasonOut[];
  kind: SeasonKind;
  /** Server decision for the selected season: write actions must be hidden or disabled when false. */
  isWritable: boolean;
  isArchive: boolean;
  setSeason(year: number): void;
}
