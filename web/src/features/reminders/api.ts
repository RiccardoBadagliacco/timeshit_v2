import { api, unwrap } from "@/lib/api/client";
import type { RemindersIn } from "@/lib/api/types";

export function fetchReminders() {
  return unwrap(api.GET("/reminders"));
}

// The API replaces the preferences: all four switches go out every time.
export function putReminders(body: RemindersIn) {
  return unwrap(api.PUT("/reminders", { body }));
}

export function undoWater() {
  return unwrap(api.DELETE("/water/last"));
}
