import { api, unwrap } from "@/lib/api/client";
import { isApiError } from "@/lib/api/errors";
import type { EntryCreate, EntryOut } from "@/lib/api/types";

/** The API answers 404 when the user has no entry in the running season yet: that is an empty state, not an error. */
export async function fetchLastEntry(): Promise<EntryOut | null> {
  try {
    return await unwrap(api.GET("/entries/last"));
  } catch (error) {
    if (isApiError(error) && error.status === 404) return null;
    throw error;
  }
}

export function createEntry(body: EntryCreate, idempotencyKey: string) {
  return unwrap(api.POST("/entries", { body, params: { header: { "Idempotency-Key": idempotencyKey } } }));
}

export function fetchWaterToday() {
  return unwrap(api.GET("/water/today"));
}

export function addWater(amountMl: number, idempotencyKey: string) {
  return unwrap(
    api.POST("/water", { body: { amount_ml: amountMl }, params: { header: { "Idempotency-Key": idempotencyKey } } }),
  );
}

