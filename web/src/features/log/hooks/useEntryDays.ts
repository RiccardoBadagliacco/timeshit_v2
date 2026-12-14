"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchEntryDays } from "../api";

export function useEntryDays(season: number, month: number) {
  return useQuery({
    queryKey: queryKeys.entryDays(season, month),
    queryFn: () => fetchEntryDays(season, month),
  });
}
