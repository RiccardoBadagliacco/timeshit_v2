"use client";

import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { stagger } from "@/components/ui/stagger";
import { KpiTile } from "@/features/bulletin/components/KpiTile";
import { formatKg } from "@/lib/format";
import { cn } from "@/lib/cn";
import { STATS_ICONS } from "../lib/icons";
import { formatInteger, formatRate } from "../lib/format";
import type { StatsTotalsOut } from "../types";

interface TotalsSectionProps {
  season: number;
  totals: StatsTotalsOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

export function TotalsSection({ season, totals, index }: TotalsSectionProps) {
  return (
    <section aria-label="Riepilogo del gruppo" className={cn("flex animate-slide-up flex-col gap-2.5", stagger(index))}>
      <div className="flex items-start justify-between gap-2.5 rounded-hud border-3 border-ink bg-sun px-4 pt-3.5 pb-4 text-ink shadow-sun">
        <div className="flex flex-col gap-0.5">
          <p className="m-0 text-label leading-none font-black tracking-label">LOG NEL {season}</p>
          <p className="m-0 font-display text-[52px] leading-[0.9]">
            <AnimatedNumber value={totals.logs} format={formatInteger} />
          </p>
        </div>
        <Chip tone="ink" tilt="right" size="md">
          {formatRate(totals.logs_per_day)} AL GIORNO
        </Chip>
      </div>
      <dl className="m-0 grid grid-cols-2 gap-2">
        <KpiTile label="MASSA" value={`${formatKg(totals.kg)} kg`} caption="in totale" icon={STATS_ICONS.mass} />
        <KpiTile label="PESO MEDIO" value={`${formatInteger(totals.avg_weight_g)} g`} caption="a log" icon={STATS_ICONS.average} />
        <KpiTile label="GIOCATORI" value={formatInteger(totals.players)} caption="con almeno un log" icon={STATS_ICONS.players} />
        <KpiTile label="GIORNI ATTIVI" value={formatInteger(totals.active_days)} caption="con almeno un log" icon={STATS_ICONS.days} />
      </dl>
    </section>
  );
}
