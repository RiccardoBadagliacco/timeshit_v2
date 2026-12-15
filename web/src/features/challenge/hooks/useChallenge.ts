"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchChallenge } from "../api";

// Every log of either team moves the score and nothing invalidates this key: always revalidate on mount.
export function useChallenge(season: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.challenge(season),
    queryFn: () => fetchChallenge(season),
    enabled,
    staleTime: 0,
    retry: false,
  });
}
