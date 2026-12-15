import { api, unwrap } from "@/lib/api/client";

export function fetchWall(season: number) {
  return unwrap(api.GET("/wall", { params: { query: { season } } }));
}
