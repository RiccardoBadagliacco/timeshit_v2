"use client";

import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";
import { fetchGeo } from "../api";
import type { GeoScope } from "../types";

// Switching MIA/TUTTI keeps the map on screen while the other scope loads, but never across seasons:
// another season's points must not show up under this season's name. The view only draws what the selected scope allows.
// A running season grows with every log and nothing else invalidates this key: always revalidate on mount.
export function useGeo(season: number, scope: GeoScope) {
  return useQuery({
    queryKey: queryKeys.geo(season, scope),
    queryFn: () => fetchGeo(season, scope),
    placeholderData: (previous, previousQuery) => (previousQuery?.queryKey[1] === season ? previous : undefined),
    staleTime: 0,
  });
}
