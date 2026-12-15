import type { WallAwardOut, WallPlaceOut } from "../types";

const MEDALS: Record<WallPlaceOut["rank"], { emoji: string; label: string }> = {
  1: { emoji: "🥇", label: "1° posto" },
  2: { emoji: "🥈", label: "2° posto" },
  3: { emoji: "🥉", label: "3° posto" },
};

export function medalOf(rank: WallPlaceOut["rank"]) {
  return MEDALS[rank];
}

export type DetailKind = "flags" | "cities";

// What an entry's `detail` list holds depends on the award: country codes for the passport, city names for the globetrotter.
const DETAIL_KINDS: Record<string, DetailKind> = {
  passaporto: "flags",
  globetrotter: "cities",
};

export function detailKind(award: Pick<WallAwardOut, "code">): DetailKind | null {
  return DETAIL_KINDS[award.code] ?? null;
}
