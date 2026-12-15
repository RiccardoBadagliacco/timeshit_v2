import { api, unwrap } from "@/lib/api/client";

export function fetchArena(season: number) {
  return unwrap(api.GET("/arena", { params: { query: { season } } }));
}

// The opaque handle, never a username: the query string ends up in access logs.
export function fetchDuel(season: number, opponent: string) {
  return unwrap(api.GET("/arena/duel", { params: { query: { season, opponent } } }));
}
