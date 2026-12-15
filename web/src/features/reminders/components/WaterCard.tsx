"use client";

import { useId } from "react";
import { Card } from "@/components/ui/Card";
import { ErrorState } from "@/components/ui/ErrorState";
import { GLASS_ML, useAddWater } from "@/features/wc/hooks/useAddWater";
import { useWaterToday } from "@/features/wc/hooks/useWaterToday";
import { formatLiters } from "@/features/wc/lib/format";
import { cn } from "@/lib/cn";
import { useUndoWater } from "../hooks/useUndoWater";
import { FALLBACK_GOAL_ML, glassesInGoal, goalText } from "../lib/glasses";
import { WaterCardSkeleton } from "./WaterCardSkeleton";

interface WaterCardProps {
  /** Water belongs to the running season, whatever season the screen is showing. */
  season: number;
  /** No season is running: the glasses are frozen and the API has nothing to say about today. */
  paused: boolean;
}

export function WaterCard({ season, paused }: WaterCardProps) {
  const headingId = useId();
  const { data, isPending, isError, refetch } = useWaterToday(season, !paused);
  const add = useAddWater(season);
  const undo = useUndoWater(season);

  if (!data && !paused) {
    if (isPending) return <WaterCardSkeleton />;
    if (isError) {
      return <ErrorState compact title="Acqua non disponibile" onRetry={() => void refetch()} />;
    }
  }

  const consumed = data?.consumed_ml ?? 0;
  const goal = data?.goal_ml ?? FALLBACK_GOAL_ML;
  const total = glassesInGoal(goal);
  const filled = Math.min(data?.glasses ?? 0, total);
  const done = data !== undefined && consumed >= goal;

  return (
    <Card tone="sky" radius="hud" role="region" aria-labelledby={headingId} className="flex animate-pop-in flex-col gap-3 p-4">
      <div className="flex items-center gap-3">
        <span
          aria-hidden="true"
          className="flex size-[52px] flex-none -rotate-4 items-center justify-center rounded-key border-3 border-ink bg-cream"
        >
          <svg viewBox="0 0 24 24" width="30" height="30" fill="none" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" className="stroke-ink">
            <path d="M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z" className="fill-sky" />
            <path d="M9 14a3 3 0 0 0 3 3" />
          </svg>
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id={headingId} className="m-0 font-display text-sub leading-none">
            Acqua di oggi
          </h2>
          <p className="m-0 text-body font-black">
            Obiettivo {goalText(goal)} · un bicchiere = {GLASS_ML} ml
          </p>
        </div>
        <p aria-live="polite" className="m-0 flex-none font-display text-title leading-none">
          {data ? `${formatLiters(consumed)}${done ? "!" : ""}` : "--"}
        </p>
      </div>
      <div
        role="img"
        aria-label={data ? `${data.glasses} ${data.glasses === 1 ? "bicchiere" : "bicchieri"} su ${total}` : "Acqua di oggi non disponibile"}
        className="grid grid-cols-8 gap-1.5"
      >
        {Array.from({ length: total }, (_, index) => (
          <span
            key={index}
            aria-hidden="true"
            className={cn("h-10 rounded-count border-2 border-ink", index < filled ? "bg-cream" : "bg-transparent")}
          />
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2.5">
        <button
          type="button"
          disabled={paused || consumed <= 0}
          onClick={() => undo.mutate()}
          className="press min-h-12 cursor-pointer rounded-key border-2 border-ink bg-cream px-2 text-lead font-black text-ink disabled:cursor-not-allowed disabled:opacity-60"
        >
          Togli un bicchiere
        </button>
        <button
          type="button"
          disabled={paused}
          onClick={() => add.mutate()}
          className="press press-drop-3 min-h-12 cursor-pointer rounded-key border-3 border-ink bg-sun px-2 font-display text-lead text-ink shadow-active disabled:cursor-not-allowed disabled:opacity-60 disabled:shadow-none"
        >
          + 1 BICCHIERE
        </button>
      </div>
    </Card>
  );
}
