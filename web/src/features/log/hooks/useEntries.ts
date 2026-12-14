"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchEntries } from "../api";

export function useEntries(season: number, month: number) {
  return useQuery({
    queryKey: queryKeys.entries(season, month),
    queryFn: () => fetchEntries(season, month),
  });
}
