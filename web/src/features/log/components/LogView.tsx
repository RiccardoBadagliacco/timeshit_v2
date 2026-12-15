"use client";

import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useLogMonth } from "../hooks/useLogMonth";
import { useSelectedDay } from "../hooks/useSelectedDay";
import { DayDetail } from "./DayDetail";
import { MonthCalendar } from "./MonthCalendar";
import { MonthKpis } from "./MonthKpis";

export function LogView() {
  const { season, month, range, setMonth } = useLogMonth();
  const { selected, select, todayIso } = useSelectedDay(season, month);

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Il registro <span className="text-accent">delle sedute</span>
          </>
        }
      />
      <MonthCalendar
        season={season}
        month={month}
        range={range}
        selectedDate={selected}
        todayIso={todayIso}
        onSelectDate={select}
        onMonthChange={setMonth}
      />
      <MonthKpis season={season} month={month} />
      <DayDetail season={season} month={month} date={selected} />
    </div>
  );
}
