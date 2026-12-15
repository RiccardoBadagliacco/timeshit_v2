"use client";

import { useId } from "react";
import { Card } from "@/components/ui/Card";
import { stagger } from "@/components/ui/stagger";
import type { SeasonKind } from "@/features/season/types";
import type { BulletinOut } from "@/lib/api/types";
import { cn } from "@/lib/cn";
import { regularityCaption, streakText } from "../lib/regularity";

interface RegularityCardProps {
  regularity: BulletinOut["regularity"];
  streak: BulletinOut["streak"];
  kind: SeasonKind;
  /** Position of the card in the screen, for the staggered entrance. */
  index: number;
}

const GAUGE = "flex size-[92px] flex-none -rotate-6 flex-col items-center justify-center gap-0.5 rounded-pill border-3 border-ink bg-sun";

export function RegularityCard({ regularity, streak, kind, index }: RegularityCardProps) {
  const headingId = useId();
  const { score } = regularity;
  return (
    <Card
      tone="cream"
      role="region"
      aria-labelledby={headingId}
      className={cn("flex animate-pop-in flex-col gap-3 p-4", stagger(index))}
    >
      <div className="flex items-center gap-3.5">
        {score === null ? (
          <div className={GAUGE}>
            <span className="px-2 text-center font-display text-body leading-tight">Ancora presto</span>
          </div>
        ) : (
          <div
            role="meter"
            aria-label="Indice di regolarità"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={score}
            aria-valuetext={`${score} su 100`}
            className={GAUGE}
          >
            <span className="font-display text-[34px] leading-none">{score}</span>
            <span className="text-tiny font-black tracking-badge">SU 100</span>
          </div>
        )}
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <h2 id={headingId} className="m-0 font-display text-sub leading-[1.1]">
            Indice di regolarità
          </h2>
          <p className="m-0 text-body leading-[1.3] font-bold">
            {score === null
              ? "Si calcola da lunedì, appena c’è un giorno da contare."
              : `Giorni coperti, orario costante e consistenza nella norma. ${regularityCaption(regularity, kind)}`}
          </p>
        </div>
      </div>
      <p className="m-0 rounded-key bg-ink px-3 py-2.5 text-body leading-[1.35] text-cream">{streakText(streak, kind)}</p>
    </Card>
  );
}
