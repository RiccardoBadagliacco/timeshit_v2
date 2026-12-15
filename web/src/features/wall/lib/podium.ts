import type { WallAwardOut, WallPlaceOut } from "../types";

const MEDAL_LABELS: Record<WallPlaceOut["rank"], string> = {
  1: "1° posto",
  2: "2° posto",
  3: "3° posto",
};

export function medalLabel(rank: WallPlaceOut["rank"]): string {
  return MEDAL_LABELS[rank];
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
