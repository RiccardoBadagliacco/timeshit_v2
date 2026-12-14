"use client";

import { useCallback, useState } from "react";
import { romeToday } from "@/lib/romeTime";
import { defaultDate } from "../lib/selection";
import { useEntryDays } from "./useEntryDays";

interface Pick {
  monthKey: string;
  date: string;
}

export function useSelectedDay(season: number, month: number) {
  const { data } = useEntryDays(season, month);
  // The pick remembers the month it was made in, so moving to another month drops it without an effect.
  const [pick, setPick] = useState<Pick | null>(null);
  const monthKey = `${season}-${month}`;
  const today = romeToday(Date.now());
  const fallback = defaultDate(season, month, today, data?.days ?? []);
  const selected = pick?.monthKey === monthKey ? pick.date : fallback;
  const select = useCallback((date: string) => setPick({ monthKey, date }), [monthKey]);
  return { selected, select, todayIso: today.iso };
}
