"use client";

import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { ArchiveBadge } from "@/features/season/components/ArchiveBadge";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useNow } from "@/features/wc/hooks/useNow";
import { romeToday } from "@/lib/romeTime";
import { useChallenge } from "../hooks/useChallenge";
import { ChallengeCard } from "./ChallengeCard";
import { ChallengeSkeleton } from "./ChallengeSkeleton";

const CLOCK_STEP_MS = 60_000;

export function SfidaView() {
  const { season, kind, isArchive } = useSeason();
  const now = useNow(CLOCK_STEP_MS);
  const challenge = useChallenge(season, kind !== "upcoming");

  let body;
  if (kind === "upcoming") {
    body = (
      <EmptyState
        icon="arena"
        title={`La stagione ${season} non è ancora iniziata`}
        description="La prima sfida parte con la stagione."
      />
    );
  } else if (challenge.data) {
    body = <ChallengeCard challenge={challenge.data} today={romeToday(now).iso} archived={kind === "archive"} />;
  } else if (challenge.isPending) {
    body = <ChallengeSkeleton />;
  } else if (challenge.isError) {
    body = (
      <ErrorState title="Sfida non disponibile" description="Non riusciamo a caricare la sfida." onRetry={() => void challenge.refetch()} />
    );
  } else {
    body = <EmptyState icon="arena" title="Nessuna sfida" description="Questa settimana non c'è una sfida in corso." />;
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Squadre a <span className="text-accent">confronto</span>
          </>
        }
        trailing={isArchive && <ArchiveBadge season={season} />}
      />
      {body}
    </div>
  );
}

