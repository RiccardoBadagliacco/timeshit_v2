"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchConfig } from "../api";

const CONFIG_STALE_MS = 10 * 60_000;

export function useConfig(season: number) {
  return useQuery({
    queryKey: queryKeys.config(season),
    queryFn: () => fetchConfig(season),
    staleTime: CONFIG_STALE_MS,
  });
}
