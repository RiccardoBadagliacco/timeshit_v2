"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useConfig } from "@/features/config/hooks/useConfig";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useBulletin } from "../hooks/useBulletin";
import { daysText, periodText } from "../lib/format";
import { BulletinContent } from "./BulletinContent";
import { BulletinEmpty } from "./BulletinEmpty";
import { BulletinSkeleton } from "./BulletinSkeleton";

export function BulletinView() {
  const { season, kind } = useSeason();
  const bulletin = useBulletin(season);
  const config = useConfig(season);
  const { data } = bulletin;
  const filled = data !== undefined && data.totals.entries > 0;

  // The labels of the bars come from the season config: if it never loads the codes are shown as they are.
  let body;
  if (data && !config.isPending) {
    body = filled ? <BulletinContent data={data} config={config.data} kind={kind} /> : <BulletinEmpty season={season} kind={kind} />;
  } else if (bulletin.isError) {
    body = (
      <ErrorState
        title="Bollettino non disponibile"
        description="Non riusciamo a caricare le tue statistiche."
        onRetry={() => void bulletin.refetch()}
      />
    );
  } else {
    body = <BulletinSkeleton />;
  }

  return (
    <div className="flex flex-col gap-3">
      <PageHeader
        subtitle={
          <>
            Bollettino <span className="text-accent">intestinale</span>
          </>
        }
      >
        <p className="m-0 text-caption font-black text-mute">
          Stagione {season}
          {filled && ` · ${periodText(data.period_from, data.period_to)} · ${daysText(data.days_in_period)}`}
        </p>
      </PageHeader>
      {body}
    </div>
  );
}
