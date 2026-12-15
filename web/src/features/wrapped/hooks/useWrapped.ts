"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchWrapped } from "../api";

// A running season keeps changing with every log and nothing invalidates this key: always revalidate on mount.
export function useWrapped(season: number) {
  return useQuery({
    queryKey: queryKeys.wrapped(season),
    queryFn: () => fetchWrapped(season),
    staleTime: 0,
  });
}
