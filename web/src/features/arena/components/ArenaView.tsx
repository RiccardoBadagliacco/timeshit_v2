"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useArena } from "../hooks/useArena";
import { ArenaContent } from "./ArenaContent";
import { ArenaSkeleton } from "./ArenaSkeleton";

export function ArenaView() {
  const { season, isWritable, isArchive } = useSeason();
  const { data, isPending, isError, refetch } = useArena(season);

  let body;
  if (data) {
    body = <ArenaContent arena={data} writable={isWritable} />;
  } else if (isPending) {
    body = <ArenaSkeleton />;
  } else if (isError) {
    body = (
      <ErrorState title="Arena non disponibile" description="Non riusciamo a caricare la classifica." onRetry={() => void refetch()} />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-end justify-between gap-2.5">
        <h1 className="m-0 font-display text-heading leading-[1.05]">
          Il secchio
          <br />
          <span className="text-sun">comune</span>
        </h1>
        {isArchive && (
          <p className="m-0 rounded-chip border-2 border-line px-2.5 py-1.5 text-label font-black tracking-badge text-mute">
            ARCHIVIO {season}
          </p>
        )}
      </div>
      {body}
    </div>
  );
}
