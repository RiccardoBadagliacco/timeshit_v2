"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useArena } from "@/features/arena/hooks/useArena";
import { BucketVote } from "./BucketVote";
import { FutureArenaSkeleton } from "./FutureArenaSkeleton";
import { SeasonFrameCard } from "./SeasonFrameCard";

interface FutureArenaProps {
  current: number;
  next: number;
  closingDay: string;
}

export function FutureArena({ current, next, closingDay }: FutureArenaProps) {
  const { data, isPending, isError, refetch } = useArena(current);

  if (data) {
    return (
      <>
        <SeasonFrameCard arena={data} current={current} next={next} />
        <BucketVote current={current} next={next} bucket={data.bucket} closingDay={closingDay} />
      </>
    );
  }
  if (isPending) return <FutureArenaSkeleton />;
  if (isError) return <ErrorState compact title="Classifica non disponibile" onRetry={() => void refetch()} />;
  return null;
}
