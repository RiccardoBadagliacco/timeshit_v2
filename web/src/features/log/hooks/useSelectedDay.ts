"use client";

import { useCallback } from "react";
import { useSearchParamState } from "@/lib/navigation/useSearchParamState";
import { romeToday } from "@/lib/romeTime";
import { defaultDate } from "../lib/selection";
import { useEntryDays } from "./useEntryDays";

export const DAY_PARAM = "giorno";

export function useSelectedDay(season: number, month: number) {
  const { data } = useEntryDays(season, month);
  const [day, setDay] = useSearchParamState(DAY_PARAM);
  const today = romeToday(Date.now());
  const fallback = defaultDate(season, month, today, data?.days ?? []);
  // A day outside the month on screen (stale link, month changed) is ignored, not shown.
  const prefix = `${season}-${String(month).padStart(2, "0")}-`;
  const selected = day !== null && /^\d{4}-\d{2}-\d{2}$/.test(day) && day.startsWith(prefix) ? day : fallback;
  const select = useCallback((date: string) => setDay(date), [setDay]);
  return { selected, select, todayIso: today.iso };
}
