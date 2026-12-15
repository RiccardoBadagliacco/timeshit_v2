"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchArena } from "../api";

export function useArena(season: number) {
  return useQuery({
    queryKey: queryKeys.arena(season),
    queryFn: () => fetchArena(season),
  });
}
