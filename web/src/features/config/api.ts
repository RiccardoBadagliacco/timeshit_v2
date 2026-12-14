import { api, unwrap } from "@/lib/api/client";

export function fetchConfig(season: number) {
  return unwrap(api.GET("/config", { params: { query: { season } } }));
}
