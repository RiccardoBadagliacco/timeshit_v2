"use client";

import { Icon } from "@/components/ui/Icon";
import { LinkCard } from "@/components/ui/LinkCard";
import { withSeason } from "@/features/season/lib/seasonResolution";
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
      <h1 className="m-0 font-display text-heading leading-[1.05]">
        Il registro
        <br />
        <span className="text-sun">delle sedute</span>
      </h1>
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
      <LinkCard
        href={withSeason("/bollettino/", season)}
        tone="sun"
        title="Bollettino intestinale"
        description="Orari, giorni, città e tutte le tue statistiche"
        leading={
          <span
            aria-hidden="true"
            className="flex size-12 shrink-0 -rotate-6 items-center justify-center rounded-pill border-2 border-ink bg-cream"
          >
            <Icon name="bollettino" size={24} />
          </span>
        }
      />
      <LinkCard
        href={withSeason("/wrapped/", season)}
        tone="sky"
        title={`Poop Wrapped ${season}`}
        description="Il tuo anno sul trono, da sbattere nel gruppo"
      />
    </div>
  );
}
