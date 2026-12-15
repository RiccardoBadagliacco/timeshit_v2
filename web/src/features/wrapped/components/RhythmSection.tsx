"use client";

import { useId } from "react";
import { stagger } from "@/components/ui/stagger";
import { StatTile } from "@/features/wc/components/StatTile";
import { cn } from "@/lib/cn";
import { formatDay, formatHour, formatInteger, formatMonth, sessionsText } from "../lib/format";
import type { WrappedOut } from "../types";

interface RhythmSectionProps {
  data: WrappedOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function RhythmSection({ data, index }: RhythmSectionProps) {
  const headingId = useId();
  const { busiest_day: day, busiest_hour: hour, busiest_month: month } = data;
  return (
    <section aria-labelledby={headingId} className={cn("flex animate-slide-up flex-col gap-3", stagger(index))}>
      <h2 id={headingId} className="m-0 font-display text-title leading-tight">
        I tuoi ritmi
      </h2>
      <div className="grid grid-cols-2 gap-3">
        {day && <StatTile label="GIORNO DI PUNTA" value={formatDay(day.date)} caption={sessionsText(day.count)} />}
        {hour && <StatTile label="ORA DI PUNTA" value={formatHour(hour.hour)} caption={sessionsText(hour.count)} />}
        {month && <StatTile label="MESE DI PUNTA" value={formatMonth(month.month)} caption={sessionsText(month.count)} />}
        <StatTile label="GIORNI ATTIVI" value={formatInteger(data.active_days)} caption="con almeno una seduta" />
      </div>
    </section>
  );
}
