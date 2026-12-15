"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchBulletin } from "../api";

// A running season changes with every log and nothing invalidates this key: always revalidate on mount.
export function useBulletin(season: number) {
  return useQuery({
    queryKey: queryKeys.bulletin(season),
    queryFn: () => fetchBulletin(season),
    staleTime: 0,
  });
}
