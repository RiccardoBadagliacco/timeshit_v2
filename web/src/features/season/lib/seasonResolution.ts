import type { SeasonOut } from "@/lib/api/types";
import type { SeasonKind } from "../types";

export const SEASON_PARAM = "season";
export const SEASON_STORAGE_KEY = "pl_season";

const MIN_YEAR = 2000;
const MAX_YEAR = 2100;

export function parseSeasonYear(raw: string | null | undefined): number | null {
  if (!raw || !/^\d{4}$/.test(raw)) return null;
  const year = Number(raw);
  return year >= MIN_YEAR && year <= MAX_YEAR ? year : null;
}

// URL first (source of truth), then the last choice stored on the device, then the running season.
export function pickSeason(
  seasons: readonly SeasonOut[],
  fromUrl: number | null,
  fromStorage: number | null,
  now: number,
): number | null {
  const known = (year: number | null): year is number =>
    year !== null && seasons.some((season) => season.year === year);
  if (known(fromUrl)) return fromUrl;
  if (known(fromStorage)) return fromStorage;
  const current = seasons.find((season) => season.is_current);
  if (current) return current.year;
  const started = seasons.find((season) => new Date(season.starts_at).getTime() <= now);
  return (started ?? seasons[0])?.year ?? null;
}

export function seasonKind(season: SeasonOut, now: number): SeasonKind {
  if (season.is_current) return "current";
  return new Date(season.ends_at).getTime() <= now ? "archive" : "upcoming";
}

export function withSeasonParam(search: URLSearchParams, season: number): string {
  const next = new URLSearchParams(search);
  next.set(SEASON_PARAM, String(season));
  return next.toString();
}

export function withSeason(href: string, season: number): string {
  return `${href}?${SEASON_PARAM}=${season}`;
}
