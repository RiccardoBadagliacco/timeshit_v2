"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useAchievements } from "../hooks/useAchievements";
import { useSearchParamState } from "@/lib/navigation/useSearchParamState";
import { FILTER_PARAM, filterFromParam, filterParam } from "../lib/filters";
import { TrofeiContent } from "./TrofeiContent";
import { TrofeiSkeleton } from "./TrofeiSkeleton";

export function TrofeiView() {
  const { season } = useSeason();
  const { data, isPending, isError, refetch } = useAchievements(season);
  const [rawFilter, setRawFilter] = useSearchParamState(FILTER_PARAM);
  const filter = filterFromParam(rawFilter);

  let body;
  if (data) {
    body = <TrofeiContent data={data} filter={filter} onFilterChange={(next) => setRawFilter(filterParam(next))} />;
  } else if (isPending) {
    body = <TrofeiSkeleton />;
  } else if (isError) {
    body = (
      <ErrorState title="Trofei non disponibili" description="Non riusciamo a caricare i trofei." onRetry={() => void refetch()} />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <PageHeader
        subtitle={
          <>
            I trofei <span className="text-accent">del trono</span>
          </>
        }
      />
      {body}
    </div>
  );
}
