"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useWrapped } from "../hooks/useWrapped";
import { WrappedContent } from "./WrappedContent";
import { WrappedEmpty } from "./WrappedEmpty";
import { WrappedSkeleton } from "./WrappedSkeleton";

export function WrappedView() {
  const { season, kind } = useSeason();
  const { data, isPending, isError, refetch } = useWrapped(season);

  let body;
  if (data && data.total > 0) body = <WrappedContent data={data} />;
  else if (isPending) body = <WrappedSkeleton />;
  else if (data) body = <WrappedEmpty season={season} kind={kind} />;
  else if (isError) {
    body = (
      <ErrorState title="Wrapped non disponibile" description="Non riusciamo a caricare il tuo riepilogo." onRetry={() => void refetch()} />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            Poop Wrapped <span className="text-accent">{season}</span>
          </>
        }
      />
      {body}
    </div>
  );
}
