import { api, unwrap } from "@/lib/api/client";

export function fetchBulletin(season: number) {
  return unwrap(api.GET("/bulletin", { params: { query: { season } } }));
}
