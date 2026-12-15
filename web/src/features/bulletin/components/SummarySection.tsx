"use client";

import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { stagger } from "@/components/ui/stagger";
import { formatKg, formatDayMonth } from "@/lib/format";
import type { BulletinOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { daysText, formatInteger, formatPerDay, wholePercent } from "../lib/format";
import { KpiTile } from "./KpiTile";

const ICON_MASS = "M6 20h12l-2-11H8zM9 9a3 3 0 0 1 6 0";
const ICON_XP = "M12 3l2.5 5.5 6 .7-4.5 4 1.3 6L12 16l-5.3 3.2 1.3-6-4.5-4 6-.7z";
const ICON_STREAK = "M12 3c1 4 5 5 5 10a5 5 0 0 1-10 0c0-3 2-4 2-6 1 1 2 2 3 2 0-2-1-4 0-6z";
const ICON_RECORD = "M13 2L4 14h7l-1 8 9-12h-7z";

/** "sedute il 12 ago", or "sedute in 24 ore" when the API has no day for it. */
function maxCaption(count: number, date: string | null): string {
  const noun = count === 1 ? "seduta" : "sedute";
  return date ? `${noun} il ${formatDayMonth(date)}` : `${noun} in 24 ore`;
}

interface SummarySectionProps {
  data: BulletinOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function SummarySection({ data, index }: SummarySectionProps) {
  const { totals, streak, season, days_in_period: days, peak_hour: peakHour } = data;
  const maxDate = totals.max_in_day_date;
  return (
    <section
      aria-label="Riepilogo della stagione"
      className={cn("flex animate-slide-up flex-col gap-2.5", stagger(index))}
    >
      <div className="flex flex-col gap-3 rounded-hud border-3 border-ink bg-sun px-4 pt-3.5 pb-4 text-ink shadow-sun">
        <div className="flex items-start justify-between gap-2.5">
          <div className="flex flex-col gap-0.5">
            <p className="m-0 text-label leading-none font-black tracking-label">SEDUTE NEL {season}</p>
            <p className="m-0 font-display text-[52px] leading-[0.9]">
              <AnimatedNumber value={totals.entries} format={formatInteger} />
            </p>
          </div>
          <div className="flex flex-none flex-col items-end gap-1.5">
            <Chip tone="ink" tilt="right" size="md">
              {formatPerDay(totals.per_day)} AL GIORNO
            </Chip>
            {peakHour !== null && <p className="m-0 text-small font-black">picco alle {peakHour}:00</p>}
          </div>
        </div>
        <div className="flex flex-col gap-1.5">
          <p className="m-0 flex justify-between gap-2 text-small font-black">
            <span>Giorni attivi</span>
            <span>
              {formatInteger(totals.active_days)} su {formatInteger(days)} · {wholePercent(totals.active_days, days)}
            </span>
          </p>
          <ProgressBar value={totals.active_days} max={days} tone="cream" size="lg" />
        </div>
      </div>
      <dl className="m-0 grid grid-cols-2 gap-2">
        <KpiTile label="MASSA" value={`${formatKg(totals.weight_g / 1000)} kg`} caption={`${formatInteger(totals.weight_per_entry_g)} g a seduta`} icon={ICON_MASS} />
        <KpiTile label="XP" value={formatInteger(totals.xp)} caption={`${formatInteger(totals.xp_per_entry)} a seduta`} icon={ICON_XP} />
        <KpiTile label="STREAK RECORD" value={daysText(streak.record)} caption="di fila, senza saltare" icon={ICON_STREAK} />
        <KpiTile
          label="RECORD IN UN GIORNO"
          value={formatInteger(totals.max_in_day)}
          caption={maxCaption(totals.max_in_day, maxDate)}
          icon={ICON_RECORD}
        />
      </dl>
    </section>
  );
}
