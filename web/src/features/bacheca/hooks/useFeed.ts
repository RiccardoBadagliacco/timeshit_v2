"use client";

import { useInfiniteQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchFeed } from "../api";

// New posts and reactions come from the others at any moment and nothing here knows about them: always revalidate on mount.
export function useFeed(season: number) {
  return useInfiniteQuery({
    queryKey: queryKeys.feed(season),
    queryFn: ({ pageParam }) => fetchFeed(season, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
    staleTime: 0,
  });
}
