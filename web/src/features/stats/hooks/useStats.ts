"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchStats } from "../api";

// A running season changes with every log and nothing invalidates this key: always revalidate on mount.
export function useStats(season: number) {
  return useQuery({
    queryKey: queryKeys.stats(season),
    queryFn: () => fetchStats(season),
    staleTime: 0,
  });
}
