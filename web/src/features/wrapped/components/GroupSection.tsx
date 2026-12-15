"use client";

import { useId } from "react";
import { Card } from "@/components/ui/Card";
import { stagger } from "@/components/ui/stagger";
import { cn } from "@/lib/cn";
import { formatDecimal, formatInteger, formatKg, sessionsText } from "../lib/format";
import type { WrappedOut } from "../types";
import { BeatsRow } from "./BeatsRow";
import { ComparisonRow } from "./ComparisonRow";

interface GroupSectionProps {
  data: WrappedOut;
  /** Position of the section in the screen, for the staggered entrance. */
  index: number;
}

function signed(value: number, format: (value: number) => string): string {
  return `${value < 0 ? "-" : "+"}${format(Math.abs(value))}`;
}

export function GroupSection({ data, index }: GroupSectionProps) {
  const headingId = useId();
  const { group, beats_pct: beats } = data;
  const compared = group.players > 1;
  const kgGap = Math.round((data.kg - group.avg_kg) * 100) / 100;
  const entriesGap = Math.round((data.total - group.avg_entries) * 10) / 10;

  return (
    <section aria-labelledby={headingId} className={cn("flex animate-slide-up flex-col gap-3", stagger(index))}>
      <h2 id={headingId} className="m-0 font-display text-sub leading-tight">
        Nel gruppo
      </h2>
      <Card className="flex flex-col gap-4 p-4">
        {compared ? (
          <ul className="m-0 flex list-none flex-col gap-3.5 p-0">
            <ComparisonRow
              label="Chili"
              mine={formatKg(data.kg)}
              average={formatKg(group.avg_kg)}
              delta={signed(kgGap, formatKg)}
              above={kgGap >= 0}
            />
            <ComparisonRow
              label="Sedute"
              mine={formatInteger(data.total)}
              average={formatDecimal(group.avg_entries)}
              delta={signed(entriesGap, formatDecimal)}
              above={entriesGap >= 0}
            />
          </ul>
        ) : (
          <p className="m-0 text-body text-mute">Sei l&apos;unico in campo: i confronti arrivano con i primi rivali.</p>
        )}
        {beats && (
          <div className="flex flex-col gap-2.5">
            <p className="m-0 text-small leading-tight font-black text-mute">Quanti giocatori superi, in percentuale</p>
            <ul className="m-0 flex list-none flex-col gap-3 p-0">
              <BeatsRow label="Chili" percent={beats.kg} />
              <BeatsRow label="Sedute" percent={beats.entries} />
              <BeatsRow label="XP" percent={beats.xp} />
              <BeatsRow label="Giorni di fila" percent={beats.streak_max} />
            </ul>
          </div>
        )}
        <p className="m-0 text-small leading-snug font-black text-mute">
          Il gruppo ({group.players === 1 ? "1 giocatore" : `${formatInteger(group.players)} giocatori`}) ha messo a verbale{" "}
          {formatKg(group.total_kg)} in {sessionsText(group.total_entries)}.
        </p>
      </Card>
    </section>
  );
}
