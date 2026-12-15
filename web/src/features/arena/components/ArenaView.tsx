"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { ArchiveBadge } from "@/features/season/components/ArchiveBadge";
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
      <PageHeader
        subtitle={
          <>
            Il secchio <span className="text-accent">comune</span>
          </>
        }
        trailing={isArchive && <ArchiveBadge season={season} />}
      />
      {body}
    </div>
  );
}
