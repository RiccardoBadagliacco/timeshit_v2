"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchLastEntry } from "../api";

export function useLastEntry(season: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.lastEntry(season),
    queryFn: fetchLastEntry,
    enabled,
  });
}
