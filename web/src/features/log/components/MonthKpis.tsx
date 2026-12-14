"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useEntryDays } from "../hooks/useEntryDays";
import { KpiTile } from "./KpiTile";

interface MonthKpisProps {
  season: number;
  month: number;
}

export function MonthKpis({ season, month }: MonthKpisProps) {
  const { data, isPending, isError, refetch } = useEntryDays(season, month);

  if (data) {
    return (
      <section aria-label="Riepilogo del mese" className="grid grid-cols-3 gap-2">
        <KpiTile index={0} value={data.kpi.total} label="LOG NEL MESE" />
        <KpiTile index={1} value={data.kpi.active_days} label="GIORNI ATTIVI" />
        <KpiTile index={2} value={data.kpi.max_in_day} label="RECORD IN 1 GIORNO" />
      </section>
    );
  }
  if (isPending) {
    return (
      <div role="status" aria-busy="true" className="grid grid-cols-3 gap-2">
        <span className="sr-only">Caricamento riepilogo</span>
        <Skeleton className="h-[72px] rounded-tile" />
        <Skeleton className="h-[72px] rounded-tile" />
        <Skeleton className="h-[72px] rounded-tile" />
      </div>
    );
  }
  if (isError) {
    return <ErrorState compact title="Riepilogo non disponibile" onRetry={() => void refetch()} />;
  }
  return null;
}
