"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchWaterToday } from "../api";

export function useWaterToday(season: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.waterToday(season),
    queryFn: fetchWaterToday,
    enabled,
  });
}
