"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ErrorState } from "@/components/ui/ErrorState";
import { useMe } from "@/features/profile/hooks/useMe";
import type { SeasonOut } from "@/lib/api/types";
import { queryKeys } from "@/lib/queryKeys";
import { useNow } from "../hooks/useNow";
import { keptItems } from "../lib/seasonReset";
import { FutureArena } from "./FutureArena";
import { ResetList } from "./ResetList";
import { SeasonResetCard } from "./SeasonResetCard";

// The countdown shows minutes: a refresh every 15s keeps it within a quarter of a minute without waking the page often.
const CLOCK_STEP_MS = 15_000;

const RESET_ITEMS = ["Livello e XP", "Trofei", "kg e classifica", "Il secchio", "La streak"] as const;

interface FutureSeasonProps {
  season: number;
  info: SeasonOut;
  /** The season running now, if any: its bucket closes where this one opens. */
  current: SeasonOut | null;
  onGoCurrent: (year: number) => void;
}

// A season that has not started takes no sessions: the screen announces the reset instead of showing the log form.
export function FutureSeason({ season, info, current, onGoCurrent }: FutureSeasonProps) {
  const now = useNow(CLOCK_STEP_MS);
  const me = useMe(current?.year ?? season);
  const queryClient = useQueryClient();
  const startsAt = Date.parse(info.starts_at);
  const started = startsAt <= now;

  // Past the start the server flips the season to current: refetching on every tick also covers a device clock a few seconds ahead of it.
  useEffect(() => {
    if (!started) return;
    void queryClient.invalidateQueries({ queryKey: queryKeys.seasons() });
    void queryClient.invalidateQueries({ queryKey: queryKeys.me(season) });
  }, [started, now, season, queryClient]);

  if (Number.isNaN(startsAt)) return <ErrorState compact title="Stagione non disponibile" />;

  const previousYear = current?.year ?? season - 1;
  return (
    <div className="flex flex-col gap-4">
      <SeasonResetCard year={season} previousYear={previousYear} startsAt={startsAt} now={now} />
      <div className="grid animate-slide-up grid-cols-2 gap-2 stagger-1">
        <ResetList title="SI AZZERA" items={RESET_ITEMS} tone="dark" />
        <ResetList title="RESTA TUO" items={keptItems(previousYear, me.data)} tone="light" />
      </div>
      {current && <FutureArena current={current.year} next={season} />}
      {current && (
        <button
          type="button"
          onClick={() => onGoCurrent(current.year)}
          className="press press-drop-6 flex min-h-14 w-full cursor-pointer items-center justify-center rounded-entry border-3 border-ink bg-sun font-display text-title text-ink shadow-sun"
        >
          Torna al {current.year} e registra
        </button>
      )}
    </div>
  );
}
