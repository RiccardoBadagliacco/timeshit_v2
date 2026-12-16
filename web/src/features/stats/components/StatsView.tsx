"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useConfig } from "@/features/config/hooks/useConfig";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useStats } from "../hooks/useStats";
import { asOfText } from "../lib/format";
import { StatsContent } from "./StatsContent";
import { StatsEmpty } from "./StatsEmpty";
import { StatsSkeleton } from "./StatsSkeleton";

export function StatsView() {
  const { season, kind } = useSeason();
  const stats = useStats(season);
  const config = useConfig(season);
  const { data } = stats;
  const filled = data !== undefined && data.totals.logs > 0;

  // The labels of the bars come from the season config: if it never loads the codes are shown as they are.
  let body;
  if (data && !config.isPending) {
    body = filled ? <StatsContent data={data} config={config.data} /> : <StatsEmpty season={season} kind={kind} />;
  } else if (stats.isError) {
    body = (
      <ErrorState
        title="Stats non disponibili"
        description="Non riusciamo a caricare le statistiche del gruppo."
        onRetry={() => void stats.refetch()}
      />
    );
  } else {
    body = <StatsSkeleton />;
  }

  return (
    <div className="flex flex-col gap-3">
      <PageHeader
        subtitle={
          <>
            I numeri <span className="text-accent">del gruppo</span>
          </>
        }
      >
        <p className="m-0 text-caption font-black text-mute">
          Stagione {season}
          {filled && data.as_of && ` · ${asOfText(data.as_of)}`}
        </p>
      </PageHeader>
      {body}
    </div>
  );
}
