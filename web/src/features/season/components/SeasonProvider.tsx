"use client";

import { useMemo, type ReactNode } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { Screen } from "@/components/ui/Screen";
import { SeasonContext } from "../SeasonContext";
import { useSeasonResolution } from "../hooks/useSeasonResolution";
import { seasonKind } from "../lib/seasonResolution";
import type { SeasonContextValue } from "../types";

interface SeasonProviderProps {
  /** Shown while the season list loads. */
  fallback: ReactNode;
  children: ReactNode;
}

export function SeasonProvider({ fallback, children }: SeasonProviderProps) {
  const resolution = useSeasonResolution();
  const ready = resolution.status === "ready" ? resolution : null;
  const season = ready?.season;
  const seasons = ready?.seasons;
  const setSeason = ready?.setSeason;

  const value = useMemo<SeasonContextValue | null>(() => {
    if (season === undefined || !seasons || !setSeason) return null;
    const selected = seasons.find((candidate) => candidate.year === season);
    if (!selected) return null;
    const kind = seasonKind(selected, Date.now());
    return {
      season,
      info: selected,
      seasons,
      kind,
      isWritable: selected.is_writable,
      isArchive: kind === "archive",
      setSeason,
    };
  }, [season, seasons, setSeason]);

  if (resolution.status === "loading") return fallback;
  if (resolution.status === "error") {
    return (
      <Screen>
        <ErrorState
          title="Stagioni non disponibili"
          description="Controlla la connessione e riprova."
          onRetry={resolution.retry}
        />
      </Screen>
    );
  }
  if (value === null) {
    return (
      <Screen>
        <ErrorState title="Nessuna stagione disponibile" description="Riprova più tardi." />
      </Screen>
    );
  }
  return <SeasonContext.Provider value={value}>{children}</SeasonContext.Provider>;
}
