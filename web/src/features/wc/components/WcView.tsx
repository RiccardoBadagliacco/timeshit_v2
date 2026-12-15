"use client";

import { useEffect, useState } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { useMe } from "@/features/profile/hooks/useMe";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useCreateEntry } from "../hooks/useCreateEntry";
import { FutureSeason } from "./FutureSeason";
import { OutcomeCard } from "./OutcomeCard";
import { ReadOnlyNotice } from "./ReadOnlyNotice";
import { StatTileSkeleton } from "./StatTileSkeleton";
import { StreakTile } from "./StreakTile";
import { WaterTile } from "./WaterTile";
import { WcHeader } from "./WcHeader";
import { WcHeaderSkeleton } from "./WcHeaderSkeleton";
import { WcLogForm } from "./WcLogForm";

export function WcView() {
  const { season, info, isWritable, kind, seasons, setSeason } = useSeason();
  const me = useMe(season);
  const create = useCreateEntry();
  const { clear } = create;
  const [round, setRound] = useState(0);
  const [now] = useState(() => Date.now());
  const writable = isWritable && me.data?.is_writable !== false;
  const current = seasons.find((item) => item.is_current) ?? null;
  const currentSeason = current?.year ?? null;

  useEffect(() => {
    clear();
  }, [season, clear]);

  const pageHeader = <PageHeader />;
  if (kind === "upcoming") {
    return (
      <div className="flex flex-col gap-4">
        {pageHeader}
        <FutureSeason season={season} info={info} current={current} onGoCurrent={setSeason} />
      </div>
    );
  }

  let header = <WcHeaderSkeleton />;
  if (me.data) header = <WcHeader me={me.data} now={now} />;
  else if (me.isError) header = <ErrorState compact title="Profilo non disponibile" onRetry={() => void me.refetch()} />;

  return (
    <div className="flex flex-col gap-4">
      {pageHeader}
      {header}
      <div className="grid grid-cols-2 gap-2">
        {me.data ? <StreakTile me={me.data} /> : <StatTileSkeleton label="Caricamento serie" />}
        {writable && <WaterTile season={season} />}
      </div>
      {!writable && <ReadOnlyNotice season={season} currentSeason={currentSeason} onGoCurrent={setSeason} />}
      {create.created ? (
        <OutcomeCard
          created={create.created}
          season={season}
          onAgain={() => {
            clear();
            setRound((value) => value + 1);
          }}
        />
      ) : (
        <WcLogForm
          key={`${season}-${round}`}
          season={season}
          writable={writable}
          focusOnMount={round > 0}
          pending={create.isPending}
          error={create.error}
          onSubmit={create.submit}
        />
      )}
    </div>
  );
}
