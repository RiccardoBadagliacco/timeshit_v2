"use client";

import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { isAccessError, isApiError } from "@/lib/api/errors";
import { queryKeys } from "@/lib/queryKeys";
import { fetchWall } from "../api";

const MAX_RETRIES = 2;

// A running season changes with every log and nothing invalidates this key: always revalidate on mount.
// The previous season stays on screen as placeholder so the season arrows keep their list while the next one loads.
// A 404 is the answer for a non-admin (or a season without a wall): retrying it only delays the not-found screen.
export function useWall(season: number) {
  return useQuery({
    queryKey: queryKeys.wall(season),
    queryFn: () => fetchWall(season),
    staleTime: 0,
    placeholderData: keepPreviousData,
    retry: (failureCount, error) =>
      !isAccessError(error) && !(isApiError(error) && error.status === 404) && failureCount < MAX_RETRIES,
  });
}
