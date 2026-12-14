"use client";

import { useState } from "react";
import { ErrorState } from "@/components/ui/ErrorState";
import { useSeason } from "@/features/season/hooks/useSeason";
import { useAchievements } from "../hooks/useAchievements";
import type { TrophyFilter } from "../lib/filters";
import { TrofeiContent } from "./TrofeiContent";
import { TrofeiSkeleton } from "./TrofeiSkeleton";

export function TrofeiView() {
  const { season } = useSeason();
  const { data, isPending, isError, refetch } = useAchievements(season);
  const [filter, setFilter] = useState<TrophyFilter>("all");

  let body;
  if (data) {
    body = <TrofeiContent data={data} filter={filter} onFilterChange={setFilter} />;
  } else if (isPending) {
    body = <TrofeiSkeleton />;
  } else if (isError) {
    body = (
      <ErrorState title="Trofei non disponibili" description="Non riusciamo a caricare i trofei." onRetry={() => void refetch()} />
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 className="m-0 font-display text-heading leading-[1.05]">
        La bacheca
        <br />
        <span className="text-sun">del trono</span>
      </h1>
      {body}
    </div>
  );
}
