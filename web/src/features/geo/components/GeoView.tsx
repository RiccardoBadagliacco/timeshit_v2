"use client";

import { useMemo } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { useConfig } from "@/features/config/hooks/useConfig";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useSearchParamState } from "@/lib/navigation/useSearchParamState";
import { useGeo } from "../hooks/useGeo";
import { sessionsOf } from "../lib/markers";
import type { GeoScope } from "../types";
import { GeoEmpty } from "./GeoEmpty";
import { GeoMap } from "./GeoMap";
import { GeoSkeleton } from "./GeoSkeleton";

export function GeoView() {
  const { season, kind, isArchive } = useSeason();
  const [vista, setVista] = useSearchParamState("vista");
  const scope: GeoScope = vista === "io" ? "mine" : "all";
  const setScope = (next: GeoScope) => setVista(next === "mine" ? "io" : "tutti");
  const { data, isPending, isError, isPlaceholderData, refetch } = useGeo(season, scope);
  const config = useConfig(season);
  const sessions = useMemo(() => sessionsOf(data, scope), [data, scope]);
  const empty = sessions.length === 0;
  // The camera frames the data once per season and scope, when that very data is in: not on every refetch, not on a placeholder.
  const fitKey = data && !isPlaceholderData && data.season === season && data.scope === scope ? `${season}:${scope}` : null;

  let overlay = null;
  if (isError && !data) {
    overlay = (
      <div className="absolute inset-x-3 top-14 z-10">
        <ErrorState title="Mappa non disponibile" description="Non riusciamo a caricare i tuoi log." onRetry={() => void refetch()} />
      </div>
    );
  } else if (isPending || (isPlaceholderData && empty)) {
    overlay = <GeoSkeleton />;
  } else if (empty) {
    overlay = (
      <div className="absolute inset-x-3 top-14 z-10">
        <GeoEmpty season={season} kind={kind} scope={scope} />
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Territorio <span className="text-accent">marcato</span>
          </>
        }
      />
      <GeoMap
        scope={scope}
        onScope={setScope}
        sessions={sessions}
        config={config.data}
        fitKey={fitKey}
        archiveYear={isArchive ? season : null}
        overlay={overlay}
      />
    </div>
  );
}
