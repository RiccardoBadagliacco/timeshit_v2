import { api, unwrap } from "@/lib/api/client";

/** The week of the season as the API describes it, or null when the season has no challenge. */
export function fetchChallenge(season: number) {
  return unwrap(api.GET("/challenge", { params: { query: { season } } }));
}
