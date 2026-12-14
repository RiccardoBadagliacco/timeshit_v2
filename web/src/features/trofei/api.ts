import { api, unwrap } from "@/lib/api/client";

export function fetchAchievements(season: number) {
  return unwrap(api.GET("/achievements", { params: { query: { season } } }));
}
