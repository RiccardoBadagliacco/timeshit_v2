import { api, unwrap } from "@/lib/api/client";

export function fetchSeasons() {
  return unwrap(api.GET("/seasons"));
}
