"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useWrapped } from "../hooks/useWrapped";
import { WrappedContent } from "./WrappedContent";
import { WrappedEmpty } from "./WrappedEmpty";
import { WrappedSkeleton } from "./WrappedSkeleton";

export function WrappedView() {
  const { season } = useSeason();
  const { data, isPending, isError, refetch } = useWrapped(season);

  if (data && data.total > 0) return <WrappedContent data={data} />;
  if (isPending) return <WrappedSkeleton />;

  // The recap card carries its own h1: every other state gets a plain one.
  return (
    <div className="flex flex-col gap-4">
      <h1 className="m-0 font-display text-heading leading-[1.05]">
        Poop Wrapped
        <br />
        <span className="text-sun">{season}</span>
      </h1>
      {data ? (
        <WrappedEmpty season={season} partial={data.partial} />
      ) : (
        isError && (
          <ErrorState
            title="Wrapped non disponibile"
            description="Non riusciamo a caricare il tuo riepilogo."
            onRetry={() => void refetch()}
          />
        )
      )}
    </div>
  );
}
