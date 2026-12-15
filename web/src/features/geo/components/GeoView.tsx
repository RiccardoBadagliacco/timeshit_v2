"use client";

import { useMemo, useState } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useGeo } from "../hooks/useGeo";
import { buildMarkers } from "../lib/markers";
import type { GeoScope } from "../types";
import { GeoEmpty } from "./GeoEmpty";
import { GeoMap } from "./GeoMap";
import { GeoSkeleton } from "./GeoSkeleton";

export function GeoView() {
  const { season, kind, isArchive } = useSeason();
  const [scope, setScope] = useState<GeoScope>("all");
  const { data, isPending, isError, isPlaceholderData, refetch } = useGeo(season, scope);
  const markers = useMemo(() => buildMarkers(data, scope), [data, scope]);
  const drawn = markers.pins.length + markers.bubbles.length;

  let overlay = null;
  if (isError && !data) {
    overlay = (
      <div className="absolute inset-x-3 top-14 z-10">
        <ErrorState title="Mappa non disponibile" description="Non riusciamo a caricare i tuoi log." onRetry={() => void refetch()} />
      </div>
    );
  } else if (isPending || (isPlaceholderData && drawn === 0)) {
    overlay = <GeoSkeleton />;
  } else if (drawn === 0) {
    overlay = (
      <div className="absolute inset-x-3 top-14 z-10">
        <GeoEmpty season={season} kind={kind} scope={scope} />
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-4">
      <h1 className="m-0 font-display text-heading leading-[1.05]">
        Territorio <span className="text-sun">marcato</span>
      </h1>
      <GeoMap
        scope={scope}
        onScope={setScope}
        markers={markers}
        cellSizeM={data?.cell_size_m ?? null}
        archiveYear={isArchive ? season : null}
        overlay={overlay}
      />
    </div>
  );
}
