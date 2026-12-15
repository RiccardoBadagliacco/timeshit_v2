"use client";

import { useCallback, useEffect } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useSeason } from "@/features/season/hooks/useSeason";
import { SEASON_PARAM } from "@/features/season/lib/seasonResolution";
import { romeToday } from "@/lib/romeTime";
import { DAY_PARAM } from "./useSelectedDay";
import { MONTH_PARAM, monthRange, resolveMonth, type MonthRange } from "../lib/monthRange";

export interface LogMonth {
  season: number;
  month: number;
  range: MonthRange;
  setMonth(month: number): void;
}

export function useLogMonth(): LogMonth {
  const { season, info } = useSeason();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();

  const range = monthRange(info, romeToday(Date.now()));
  const monthParam = searchParams.get(MONTH_PARAM);
  const month = resolveMonth(monthParam, range);
  const seasonInUrl = searchParams.get(SEASON_PARAM) === String(season);

  const replaceMonth = useCallback(
    (next: number) => {
      const params = new URLSearchParams(searchParams.toString());
      params.set(SEASON_PARAM, String(season));
      if (!params.get(DAY_PARAM)?.startsWith(`${season}-${String(next).padStart(2, "0")}-`)) params.delete(DAY_PARAM);
      params.set(MONTH_PARAM, String(next));
      router.replace(`${pathname}?${params.toString()}`, { scroll: false });
    },
    [router, pathname, searchParams, season],
  );

  // A missing or out-of-range ?month= (also after switching to a season with fewer months) is
  // rewritten so the URL names the month on screen. It waits for the season to be in the URL first.
  useEffect(() => {
    if (seasonInUrl && monthParam !== String(month)) replaceMonth(month);
  }, [seasonInUrl, monthParam, month, replaceMonth]);

  return { season, month, range, setMonth: replaceMonth };
}
