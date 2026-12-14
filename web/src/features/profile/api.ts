import { api, unwrap } from "@/lib/api/client";

export function fetchMe(season: number) {
  return unwrap(api.GET("/me", { params: { query: { season } } }));
}
