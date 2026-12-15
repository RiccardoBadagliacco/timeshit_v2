"use client";

import { useQuery } from "@tanstack/react-query";
import { isApiError } from "@/lib/api/errors";
import { queryKeys } from "@/lib/queryKeys";
import { fetchDuel } from "../api";

const MAX_RETRIES = 2;

export function useDuel(season: number, opponent: string | null) {
  return useQuery({
    queryKey: queryKeys.duel(season, opponent ?? ""),
    queryFn: () => fetchDuel(season, opponent ?? ""),
    enabled: opponent !== null,
    // A 404 is a final answer (the player left or has no data this season): retrying cannot change it.
    retry: (failureCount, error) => !(isApiError(error) && error.status < 500) && failureCount < MAX_RETRIES,
  });
}
