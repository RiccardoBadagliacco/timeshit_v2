"use client";

import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useMe } from "../hooks/useMe";
import { HudSkeleton } from "./HudSkeleton";
import { HudView } from "./HudView";

export function Hud() {
  const { season } = useSeason();
  const { data, isPending, isError, refetch } = useMe(season);

  if (data) return <HudView me={data} />;
  if (isPending) return <HudSkeleton />;
  if (isError) {
    return <ErrorState compact title="Profilo non disponibile" onRetry={() => void refetch()} />;
  }
  return null;
}
