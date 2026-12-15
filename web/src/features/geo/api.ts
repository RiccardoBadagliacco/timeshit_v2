import { api, unwrap } from "@/lib/api/client";
import type { GeoScope } from "./types";

export function fetchGeo(season: number, scope: GeoScope) {
  return unwrap(api.GET("/geo", { params: { query: { season, scope } } }));
}
