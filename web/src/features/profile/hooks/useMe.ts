"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchMe } from "../api";

export function useMe(season: number) {
  return useQuery({
    queryKey: queryKeys.me(season),
    queryFn: () => fetchMe(season),
  });
}
