"use client";

import { Button } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { Skeleton } from "@/components/ui/Skeleton";
import { GLASS_ML, useAddWater } from "../hooks/useAddWater";
import { useWaterToday } from "../hooks/useWaterToday";
import { formatLiters } from "../lib/format";
import { StatTile } from "./StatTile";

interface WaterTileProps {
  season: number;
}

export function WaterTile({ season }: WaterTileProps) {
  const { data, isPending, isError, refetch } = useWaterToday(season, true);
  const add = useAddWater(season);

  if (data) {
    const done = data.consumed_ml >= data.goal_ml;
    return (
      <button
        type="button"
        onClick={() => add.mutate()}
        aria-label={`Aggiungi un bicchiere d'acqua (${GLASS_ML} ml). Oggi ${formatLiters(data.consumed_ml)} su ${formatLiters(data.goal_ml)}, ${data.glasses} bicchieri`}
        className="press press-drop-5 flex min-w-0 animate-pop-in cursor-pointer flex-col gap-[3px] rounded-tile border-2 border-line bg-surface px-2.5 pt-2.5 pb-2 text-left text-cream shadow-hud stagger-1"
      >
        <span className="flex items-center justify-between gap-1 text-tiny font-black tracking-label text-mute">
          ACQUA
          <span className="rounded-pill bg-sky px-1.5 py-0.5 font-display leading-none text-ink">+1</span>
        </span>
        <span className="font-display text-stat leading-none">{formatLiters(data.consumed_ml)}</span>
        <ProgressBar value={data.consumed_ml} max={data.goal_ml} tone="sky" size="sm" className="my-0.5 w-full" />
        <span className="text-label font-bold text-mute">
          {done ? "obiettivo centrato" : `obiettivo ${formatLiters(data.goal_ml)}`}
        </span>
      </button>
    );
  }
  if (isPending) {
    return (
      <div role="status" aria-busy="true">
        <span className="sr-only">Caricamento acqua</span>
        <Skeleton className="h-full min-h-[84px] rounded-tile" />
      </div>
    );
  }
  if (isError) {
    return (
      <StatTile
        label="ACQUA"
        value="--"
        caption={
          <Button variant="inset" className="mt-1 w-full" onClick={() => void refetch()}>
            Riprova
          </Button>
        }
      />
    );
  }
  return null;
}
