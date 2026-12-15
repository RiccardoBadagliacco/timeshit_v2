import { api, unwrap } from "@/lib/api/client";
import type { ReactionId } from "./lib/reactions";

export function fetchFeed(season: number, cursor: string | null) {
  return unwrap(api.GET("/feed", { params: { query: { season, ...(cursor ? { cursor } : {}) } } }));
}

// PUT adds the caller's reaction, DELETE takes it back: both answer with the entry's reactions as the server counts them.
export function setReaction(entryId: string, emoji: ReactionId, present: boolean) {
  const params = { params: { path: { entry_public_id: entryId, emoji } } };
  const path = "/feed/{entry_public_id}/reactions/{emoji}";
  return unwrap(present ? api.PUT(path, params) : api.DELETE(path, params));
}
