"use client";

import { notFound } from "next/navigation";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/features/navigation/components/PageHeader";
import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { isApiError } from "@/lib/api/errors";
import { useWall } from "../hooks/useWall";
import { SeasonNav } from "./SeasonNav";
import { WallContent } from "./WallContent";
import { WallSkeleton } from "./WallSkeleton";

// Anything else that answers 404 is a non-admin asking for a route that "does not exist".
const NO_WALL_FOR_SEASON = "season_not_found";

export function WallView() {
  const { season, setSeason } = useSeason();
  const wall = useWall(season);
  const { data, error } = wall;

  if (isApiError(error) && error.status === 404 && error.detail !== NO_WALL_FOR_SEASON) notFound();

  // While the next season loads, `data` is still the previous one (placeholder): it must not be shown as this season's.
  const fresh = data !== undefined && !wall.isPlaceholderData;
  let body;
  if (fresh) {
    body = <WallContent data={data} />;
  } else if (isApiError(error) && error.detail === NO_WALL_FOR_SEASON) {
    body = <EmptyState icon="trofei" title="Nessun premio" description={`Per la stagione ${season} non c'è ancora un Wall.`} />;
  } else if (wall.isError) {
    body = (
      <ErrorState
        title="Wall of WC non disponibile"
        description="Non riusciamo a caricare i premi della stagione."
        onRetry={() => void wall.refetch()}
      />
    );
  } else {
    body = <WallSkeleton />;
  }

  return (
    <div className="flex flex-col gap-3.5">
      <PageHeader
        subtitle={
          <>
            I premi <span className="text-accent">della stagione</span>
          </>
        }
        trailing={<SeasonNav season={season} years={data?.seasons ?? []} onSelect={setSeason} />}
      />
      {body}
    </div>
  );
}
