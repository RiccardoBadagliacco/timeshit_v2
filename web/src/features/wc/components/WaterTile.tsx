"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { withSeason } from "@/features/season/lib/seasonResolution";
import { GLASS_ML, useAddWater } from "../hooks/useAddWater";
import { useWaterToday } from "../hooks/useWaterToday";
import { formatLiters } from "../lib/format";
import { StatTile } from "./StatTile";
import { StatTileSkeleton } from "./StatTileSkeleton";

interface WaterTileProps {
  season: number;
}

export function WaterTile({ season }: WaterTileProps) {
  const { data, isPending, isError, refetch } = useWaterToday(season, true);
  const add = useAddWater(season);

  if (data) {
    const done = data.consumed_ml >= data.goal_ml;
    return (
      <div className="relative flex min-w-0 animate-pop-in stagger-1">
        <Link
          href={withSeason("/promemoria/", season)}
          aria-label={`Acqua di oggi: ${formatLiters(data.consumed_ml)} su ${formatLiters(data.goal_ml)}. Apri Promemoria`}
          className="press press-drop-5 flex w-full min-w-0 flex-col gap-[3px] rounded-tile border-2 border-line bg-surface px-2.5 pt-2.5 pb-2 text-left text-cream no-underline shadow-hud"
        >
          <span className="text-tiny font-black tracking-label text-mute">ACQUA</span>
          <span className="font-display text-stat leading-none">{formatLiters(data.consumed_ml)}</span>
          <ProgressBar value={data.consumed_ml} max={data.goal_ml} tone="sky" size="sm" className="my-0.5 w-full" />
          <span className="text-label font-bold text-mute">
            {done ? "obiettivo centrato" : `obiettivo ${formatLiters(data.goal_ml)}`}
          </span>
        </Link>
        <button
          type="button"
          onClick={() => add.mutate()}
          aria-label={`Aggiungi un bicchiere d'acqua (${GLASS_ML} ml). Oggi ${formatLiters(data.consumed_ml)} su ${formatLiters(data.goal_ml)}, ${data.glasses} bicchieri`}
          className="press absolute top-0 right-0 flex h-11 w-12 cursor-pointer items-start justify-end border-0 bg-transparent p-0 pt-2.5 pr-2.5"
        >
          <span
            aria-hidden="true"
            className="rounded-pill bg-sky px-1.5 py-0.5 font-display text-tiny leading-none text-ink"
          >
            +1
          </span>
        </button>
      </div>
    );
  }
  if (isPending) return <StatTileSkeleton label="Caricamento acqua" />;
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
