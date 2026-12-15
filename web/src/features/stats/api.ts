import { api, unwrap } from "@/lib/api/client";

export function fetchStats(season: number) {
  return unwrap(api.GET("/stats", { params: { query: { season } } }));
}
