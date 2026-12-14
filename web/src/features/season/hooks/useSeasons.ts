"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchSeasons } from "../api";

const SEASONS_STALE_MS = 5 * 60_000;

export function useSeasons() {
  return useQuery({
    queryKey: queryKeys.seasons(),
    queryFn: fetchSeasons,
    staleTime: SEASONS_STALE_MS,
  });
}
