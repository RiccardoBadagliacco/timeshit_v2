import { api, unwrap } from "@/lib/api/client";

export function fetchWrapped(season: number) {
  return unwrap(api.GET("/wrapped", { params: { query: { season } } }));
}
