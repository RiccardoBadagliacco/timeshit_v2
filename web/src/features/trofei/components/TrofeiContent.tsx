"use client";

import { useEffect, useMemo } from "react";
import { useSearchParams } from "next/navigation";
import { EmptyState } from "@/components/ui/EmptyState";
import { Sheet } from "@/components/ui/Sheet";
import { useTrophyDetail } from "../hooks/useTrophyDetail";
import { groupTrophies } from "../lib/categories";
import { countByFilter, type TrophyFilter } from "../lib/filters";
import { TROPHY_PARAM } from "../lib/links";
import type { AchievementsOut } from "../types";
import { StatusFilter } from "./StatusFilter";
import { SummaryCard } from "./SummaryCard";
import { TargetsSection } from "./TargetsSection";
import { TrophyDetail } from "./TrophyDetail";
import { TrophySection } from "./TrophySection";

interface TrofeiContentProps {
  data: AchievementsOut;
  filter: TrophyFilter;
  onFilterChange: (filter: TrophyFilter) => void;
}

export function TrofeiContent({ data, filter, onFilterChange }: TrofeiContentProps) {
  const { code, open, close } = useTrophyDetail();
  const trophies = data.achievements;
  const groups = useMemo(() => groupTrophies(trophies, filter), [trophies, filter]);
  const linked = useSearchParams().get(TROPHY_PARAM);

  // A link to one trophy opens its sheet once; the code leaves the URL first, so the sheet's history entry sits on the clean URL.
  useEffect(() => {
    if (linked === null) return;
    const url = new URL(window.location.href);
    url.searchParams.delete(TROPHY_PARAM);
    window.history.replaceState(null, "", `${url.pathname}${url.search}`);
    if (trophies.some((trophy) => trophy.code === linked)) open(linked, null);
  }, [linked, trophies, open]);

  if (trophies.length === 0) {
    return <EmptyState icon="trofei" title="Nessun trofeo" description="Questa stagione non ha ancora trofei da sbloccare." />;
  }

  const selected = code === null ? null : (trophies.find((trophy) => trophy.code === code) ?? null);
  const shown = groups.reduce((sum, group) => sum + group.items.length, 0);
  const counts = {
    all: trophies.length,
    done: countByFilter(trophies, "done"),
    todo: countByFilter(trophies, "todo"),
  };

  return (
    <>
      <SummaryCard unlocked={data.summary.unlocked} total={data.summary.total} />
      <TargetsSection targets={data.targets} onOpen={open} />
      <StatusFilter value={filter} counts={counts} onChange={onFilterChange} />
      <p role="status" className="sr-only">
        {shown} trofei mostrati
      </p>
      {groups.length === 0 ? (
        <EmptyState
          icon="trofei"
          title={filter === "done" ? "Ancora nessun trofeo" : "Tutto sbloccato"}
          description={filter === "done" ? "Il primo è vicino: guarda cosa hai nel mirino." : "Non ti resta nessun trofeo da sbloccare."}
        />
      ) : (
        groups.map((group) => <TrophySection key={group.category} group={group} onOpen={open} />)
      )}
      <Sheet open={selected !== null} onClose={close} title={selected?.title ?? ""}>
        {selected && <TrophyDetail trophy={selected} />}
      </Sheet>
    </>
  );
}
