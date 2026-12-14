"use client";

import { useMemo } from "react";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { useEntryDays } from "../hooks/useEntryDays";
import type { MonthRange } from "../lib/monthRange";
import { CalendarGrid } from "./CalendarGrid";
import { CalendarSkeleton } from "./CalendarSkeleton";
import { MonthNav } from "./MonthNav";

interface MonthCalendarProps {
  season: number;
  month: number;
  range: MonthRange;
  selectedDate: string | null;
  todayIso: string;
  onSelectDate: (date: string) => void;
  onMonthChange: (month: number) => void;
}

export function MonthCalendar({
  season,
  month,
  range,
  selectedDate,
  todayIso,
  onSelectDate,
  onMonthChange,
}: MonthCalendarProps) {
  const { data, isPending, isError, refetch } = useEntryDays(season, month);
  const counts = useMemo(() => new Map((data?.days ?? []).map((day) => [day.date, day.count])), [data]);

  let body;
  if (data) {
    body = (
      <CalendarGrid
        key={`${season}-${month}`}
        year={season}
        month={month}
        counts={counts}
        selectedDate={selectedDate}
        todayIso={todayIso}
        onSelect={onSelectDate}
      />
    );
  } else if (isPending) {
    body = <CalendarSkeleton year={season} month={month} />;
  } else if (isError) {
    body = <ErrorState compact title="Calendario non disponibile" onRetry={() => void refetch()} />;
  }

  return (
    <Card className="-mx-1 flex flex-col gap-3 px-1 py-3.5 phone:mx-0 phone:px-2.5">
      <MonthNav
        season={season}
        month={month}
        total={data?.kpi.total ?? null}
        canPrev={month > range.min}
        canNext={month < range.max}
        onPrev={() => onMonthChange(month - 1)}
        onNext={() => onMonthChange(month + 1)}
      />
      {body}
    </Card>
  );
}
