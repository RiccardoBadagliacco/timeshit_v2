"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchAchievements } from "../api";

export function useAchievements(season: number) {
  return useQuery({
    queryKey: queryKeys.achievements(season),
    queryFn: () => fetchAchievements(season),
  });
}
