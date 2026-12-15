import Link from "next/link";
import { EmptyState } from "@/components/ui/EmptyState";
import { buttonStyles } from "@/components/ui/buttonStyles";
import { withSeason } from "@/features/season/lib/seasonResolution";
import type { SeasonKind } from "@/features/season/types";

interface StatsEmptyProps {
  season: number;
  /** What the selected season is: an upcoming one has nothing to log yet, a running one does. */
  kind: SeasonKind;
}

export function StatsEmpty({ season, kind }: StatsEmptyProps) {
  if (kind === "upcoming") {
    return (
      <EmptyState
        icon="bollettino"
        title={`La stagione ${season} non è ancora iniziata`}
        description="Le statistiche del gruppo si compilano dal primo log."
      />
    );
  }
  if (kind === "archive") {
    return (
      <EmptyState icon="bollettino" title={`Nessun log nel ${season}`} description="In quell’anno il gruppo non ha registrato niente." />
    );
  }
  return (
    <EmptyState icon="bollettino" title={`Nessun log nel ${season}`} description="Appena qualcuno del gruppo registra un log, le statistiche partono da qui.">
      <Link href={withSeason("/wc/", season)} className={buttonStyles("primary", "md")}>
        Vai al WC
      </Link>
    </EmptyState>
  );
}
