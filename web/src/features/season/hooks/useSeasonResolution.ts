"use client";

import { useCallback, useEffect } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import type { SeasonOut } from "@/lib/api/types";
import { readStorage, writeStorage } from "@/lib/storage/safeStorage";
import {
  SEASON_PARAM,
  SEASON_STORAGE_KEY,
  parseSeasonYear,
  pickSeason,
  withSeasonParam,
} from "../lib/seasonResolution";
import { useSeasons } from "./useSeasons";

export type SeasonResolution =
  | { status: "loading" }
  | { status: "error"; retry(): void }
  | { status: "empty" }
  | { status: "ready"; season: number; seasons: readonly SeasonOut[]; setSeason(year: number): void };

export function useSeasonResolution(): SeasonResolution {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { data: seasons, isError, refetch } = useSeasons();

  const paramValue = searchParams.get(SEASON_PARAM);
  const season =
    seasons === undefined
      ? null
      : pickSeason(
          seasons,
          parseSeasonYear(paramValue),
          parseSeasonYear(readStorage(SEASON_STORAGE_KEY)),
          Date.now(),
        );

  const replaceSeasonInUrl = useCallback(
    (year: number) => {
      router.replace(`${pathname}?${withSeasonParam(new URLSearchParams(searchParams.toString()), year)}`);
    },
    [router, pathname, searchParams],
  );

  // A missing or unknown ?season= is rewritten so the URL always names the season on screen.
  useEffect(() => {
    if (season === null) return;
    writeStorage(SEASON_STORAGE_KEY, String(season));
    if (paramValue !== String(season)) replaceSeasonInUrl(season);
  }, [season, paramValue, replaceSeasonInUrl]);

  const setSeason = useCallback(
    (year: number) => {
      if (year === season || !seasons?.some((candidate) => candidate.year === year)) return;
      writeStorage(SEASON_STORAGE_KEY, String(year));
      replaceSeasonInUrl(year);
      void queryClient.invalidateQueries();
    },
    [season, seasons, replaceSeasonInUrl, queryClient],
  );

  if (isError && seasons === undefined) return { status: "error", retry: () => void refetch() };
  if (seasons === undefined) return { status: "loading" };
  if (season === null) return { status: "empty" };
  return { status: "ready", season, seasons, setSeason };
}
