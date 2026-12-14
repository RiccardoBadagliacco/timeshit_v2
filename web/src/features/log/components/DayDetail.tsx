"use client";

import { useMemo } from "react";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";
import { Chip } from "@/components/ui/Chip";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { Skeleton } from "@/components/ui/Skeleton";
import { stagger } from "@/components/ui/stagger";
import { useConfig } from "@/features/config/hooks/useConfig";
import { useEntries } from "../hooks/useEntries";
import { dayTitle } from "../lib/monthCalendar";
import { EntryCard } from "./EntryCard";

interface DayDetailProps {
  season: number;
  month: number;
  /** YYYY-MM-DD of the selected day, null when nothing is selected. */
  date: string | null;
}

export function DayDetail({ season, month, date }: DayDetailProps) {
  const { data, isPending, isError, refetch } = useEntries(season, month);
  // Labels are a nicety: when the config is unavailable the entries still show with their codes.
  const { data: config } = useConfig(season);

  const entries = useMemo(
    () =>
      (data?.entries ?? [])
        .filter((entry) => entry.local_date === date)
        .sort((a, b) => a.occurred_at.localeCompare(b.occurred_at)),
    [data, date],
  );

  if (date === null) {
    return <EmptyState icon="log" title="Scegli un giorno" description="Tocca un giorno del calendario per vedere i suoi log." />;
  }

  const title = dayTitle(date);
  const xp = entries.reduce((sum, entry) => sum + entry.xp, 0);

  let body;
  if (data) {
    body =
      entries.length > 0 ? (
        <ul aria-label={`Log di ${title}`} className="m-0 flex list-none flex-col gap-3 p-0">
          {entries.map((entry, index) => (
            <li key={entry.id} className={`animate-slide-up ${stagger(index)}`}>
              <EntryCard entry={entry} config={config} />
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState icon="wc" title="Nessun log" description="Questo giorno è rimasto a secco." />
      );
  } else if (isPending) {
    body = (
      <div role="status" aria-busy="true">
        <span className="sr-only">Caricamento log</span>
        <Skeleton className="h-[82px] w-full rounded-entry" />
      </div>
    );
  } else if (isError) {
    body = <ErrorState compact title="Log non disponibili" onRetry={() => void refetch()} />;
  }

  return (
    <section aria-label={`Dettaglio di ${title}`} className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2.5">
        <h2 className="m-0 font-display text-sub leading-tight">{title}</h2>
        {entries.length > 0 && (
          <Chip tone="sun" tilt="right" size="md">
            +<AnimatedNumber value={xp} durationMs={500} /> XP
          </Chip>
        )}
      </div>
      {body}
    </section>
  );
}
