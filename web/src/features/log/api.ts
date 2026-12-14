import { api, unwrap } from "@/lib/api/client";

export function fetchEntryDays(season: number, month: number) {
  return unwrap(api.GET("/entries/days", { params: { query: { season, month } } }));
}

export function fetchEntries(season: number, month: number) {
  return unwrap(api.GET("/entries", { params: { query: { season, month } } }));
}
